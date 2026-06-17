
import torch
import numpy as np
import models as mo
import WordMetrics
import WordMatching as wm
import epitran
import ModelInterfaces as mi
import AIModels
import RuleBasedModels
from phonemes.arpabet_to_ipa import sentence_phonemes_to_ipa
from scoring.phoneme_distance import phoneme_edit_distance, word_pronunciation_score
from scoring.weighted_distance import load_phoneme_costs, weighted_phoneme_edit_distance, adjust_score_for_confidence
from alignment.whisperx_aligner import WhisperXAligner, AlignmentResult
from prosody.prosody_analyzer import ProsodyAnalyzer, ProsodyResult
from feedback.error_detector import detect_all_errors, WordErrors
from feedback.feedback_generator import FeedbackGenerator
from string import punctuation
import time


def getTrainer(language: str):

    asr_model = mo.getASRModel(language,use_whisper=True)
    phonem_converter = RuleBasedModels.get_phonem_converter(language)

    trainer = PronunciationTrainer(
        asr_model, phonem_converter)

    return trainer


class PronunciationTrainer:
    current_transcript: str
    current_ipa: str

    current_recorded_audio: torch.Tensor
    current_recorded_transcript: str
    current_recorded_word_locations: list
    current_recorded_intonations: torch.tensor
    current_words_pronunciation_accuracy = []
    categories_thresholds = np.array([80, 60, 59])

    sampling_rate = 16000

    def __init__(self, asr_model: mi.IASRModel, word_to_ipa_coverter: mi.ITextToPhonemModel) -> None:
        self.asr_model = asr_model
        self.ipa_converter = word_to_ipa_coverter
        self._phoneme_costs = load_phoneme_costs()
        self._aligner = WhisperXAligner()
        self._prosody_analyzer = ProsodyAnalyzer(self.sampling_rate)
        self._feedback_generator = FeedbackGenerator()

    def _phonemes_to_ipa_string(self, phoneme_data):
        if isinstance(phoneme_data, str):
            return phoneme_data
        if isinstance(phoneme_data, list) and phoneme_data:
            if isinstance(phoneme_data[0], list):
                return sentence_phonemes_to_ipa(phoneme_data)
            return sentence_phonemes_to_ipa([phoneme_data])
        return ''

    def _flatten_phonemes(self, phoneme_data):
        if isinstance(phoneme_data, list) and phoneme_data:
            if isinstance(phoneme_data[0], list):
                return phoneme_data[0]
            return phoneme_data
        if isinstance(phoneme_data, str) and phoneme_data:
            return phoneme_data
        return []

    def getTranscriptAndWordsLocations(self, audio_length_in_samples: int):

        audio_transcript = self.asr_model.getTranscript()
        word_locations_in_samples = self.asr_model.getWordLocations()

        fade_duration_in_samples = 0.05*self.sampling_rate
        word_locations_in_samples = [(int(np.maximum(0, word['start_ts']-fade_duration_in_samples)), int(np.minimum(
            audio_length_in_samples-1, word['end_ts']+fade_duration_in_samples))) for word in word_locations_in_samples]

        return audio_transcript, word_locations_in_samples

    def getWordsRelativeIntonation(self, Audio: torch.tensor, word_locations: list):
        intonations = torch.zeros((len(word_locations), 1))
        intonation_fade_samples = 0.3*self.sampling_rate
        print(intonations.shape)
        for word in range(len(word_locations)):
            intonation_start = int(np.maximum(
                0, word_locations[word][0]-intonation_fade_samples))
            intonation_end = int(np.minimum(
                Audio.shape[1]-1, word_locations[word][1]+intonation_fade_samples))
            intonations[word] = torch.sqrt(torch.mean(
                Audio[0][intonation_start:intonation_end]**2))

        intonations = intonations/torch.mean(intonations)
        return intonations

    ##################### ASR Functions ###########################

    def processAudioForGivenText(self, recordedAudio: torch.Tensor = None, real_text=None, language="en"):

        start = time.time()
        recording_transcript, recording_ipa, word_locations, word_confidences = self.getAudioTranscript(
            recordedAudio)
        print('Time for NN to transcript audio: ', str(time.time()-start))

        start = time.time()
        alignment_result = None
        try:
            alignment_result = self._aligner.align(recordedAudio, real_text or recording_transcript, language=language)
            print('WhisperX alignment succeeded:', len(alignment_result.words), 'words')
        except Exception as e:
            print('WhisperX alignment failed, using DTW fallback:', e)
        print('Time for alignment: ', str(time.time()-start))

        start = time.time()
        if alignment_result and alignment_result.words:
            real_and_transcribed_words, real_and_transcribed_words_ipa, mapped_words_indices, mapped_confidences = self.matchSampleAndRecordedWordsFromAlignment(
                real_text, recording_transcript, alignment_result, word_confidences)
            start_time, end_time = self.getWordLocationsFromAlignment(alignment_result, mapped_words_indices)
        else:
            real_and_transcribed_words, real_and_transcribed_words_ipa, mapped_words_indices, mapped_confidences = self.matchSampleAndRecordedWords(
                real_text, recording_transcript, word_confidences)
            start_time, end_time = self.getWordLocationsFromRecordInSeconds(
                word_locations, mapped_words_indices)
        print('Time for matching transcripts: ', str(time.time()-start))

        pronunciation_accuracy, current_words_pronunciation_accuracy = self.getPronunciationAccuracy(
            real_and_transcribed_words, mapped_confidences=mapped_confidences)

        pronunciation_categories = self.getWordsPronunciationCategory(
            current_words_pronunciation_accuracy)

        start = time.time()
        prosody_result = None
        try:
            word_boundaries_for_prosody = []
            if alignment_result and alignment_result.words:
                for i, w in enumerate(alignment_result.words):
                    if i < len(mapped_words_indices) and mapped_words_indices[i] >= 0:
                        word_boundaries_for_prosody.append({
                            "word": w.word,
                            "start": w.start,
                            "end": w.end,
                        })
            prosody_result = self._prosody_analyzer.analyze(recordedAudio, word_boundaries_for_prosody)
        except Exception as e:
            print(f'Prosody analysis failed: {e}')
        print('Time for prosody analysis: ', str(time.time()-start))

        word_errors = []
        word_feedback = []
        try:
            word_errors = detect_all_errors(
                real_and_transcribed_words_ipa,
                word_scores=current_words_pronunciation_accuracy,
                costs=self._phoneme_costs,
            )
            word_feedback = self._feedback_generator.generate_feedback(word_errors)
        except Exception as e:
            print(f'Error detection/feedback failed: {e}')
            for idx, (ref, hyp) in enumerate(real_and_transcribed_words_ipa):
                score = current_words_pronunciation_accuracy[idx] if idx < len(current_words_pronunciation_accuracy) else 100.0
                word = ""
                if isinstance(ref, list) and len(ref) > 0:
                    word = "".join(ref)
                elif isinstance(ref, str):
                    word = ref
                word_feedback.append({
                    "word": word,
                    "score": score,
                    "errors": [],
                    "feedback": "Great pronunciation!" if score >= 80 else "Try again.",
                })

        detected_count = sum(1 for w in real_and_transcribed_words if w[1] != '-')
        completeness = round(detected_count / len(real_and_transcribed_words) * 100) if real_and_transcribed_words else 100.0
        fluency = round(prosody_result.speech_rate_score * 0.5 + prosody_result.pause_score * 0.5, 1) if prosody_result else 50.0

        result = {'recording_transcript': recording_transcript,
                  'real_and_transcribed_words': real_and_transcribed_words,
                  'recording_ipa': recording_ipa, 'start_time': start_time, 'end_time': end_time,
                  'real_and_transcribed_words_ipa': real_and_transcribed_words_ipa, 'pronunciation_accuracy': pronunciation_accuracy,
                  'pronunciation_categories': pronunciation_categories,
                  'word_confidences': mapped_confidences,
                  'alignment_result': alignment_result,
                  'prosody': prosody_result,
                  'word_errors': word_errors,
                  'word_feedback': word_feedback,
                  'completeness': completeness,
                  'fluency': fluency}

        return result

    def getAudioTranscript(self, recordedAudio: torch.Tensor = None):
        current_recorded_audio = recordedAudio

        current_recorded_audio = self.preprocessAudio(
            current_recorded_audio)

        self.asr_model.processAudio(current_recorded_audio)

        current_recorded_transcript, current_recorded_word_locations = self.getTranscriptAndWordsLocations(
            current_recorded_audio.shape[1])
        current_recorded_ipa = self.ipa_converter.convertToPhonem(
            current_recorded_transcript)
        current_recorded_ipa = self._phonemes_to_ipa_string(current_recorded_ipa)
        word_confidences = self.asr_model.getWordConfidences()

        return current_recorded_transcript, current_recorded_ipa, current_recorded_word_locations, word_confidences

    def getWordLocationsFromRecordInSeconds(self, word_locations, mapped_words_indices) -> list:
        start_time = []
        end_time = []
        for word_idx in range(len(mapped_words_indices)):
            start_time.append(float(word_locations[mapped_words_indices[word_idx]]
                                    [0])/self.sampling_rate)
            end_time.append(float(word_locations[mapped_words_indices[word_idx]]
                                  [1])/self.sampling_rate)
        return ' '.join([str(time) for time in start_time]), ' '.join([str(time) for time in end_time])

    ##################### END ASR Functions ###########################

    ##################### Evaluation Functions ###########################
    def matchSampleAndRecordedWordsFromAlignment(self, real_text, recorded_transcript, alignment_result, word_confidences=None):
        words_estimated = recorded_transcript.split()
        words_real = real_text.split() if real_text else self.current_transcript[0].split()

        alignment_words = alignment_result.words
        mapped_words = []
        mapped_words_indices = []
        mapped_confidences = []

        for real_idx, real_word in enumerate(words_real):
            best_match_idx = -1
            best_match_word = '-'
            best_distance = float('inf')

            for align_idx, align_word in enumerate(alignment_words):
                distance = WordMetrics.edit_distance_python(
                    align_word.word.lower(), real_word.lower())
                if distance < best_distance:
                    best_distance = distance
                    best_match_idx = align_idx
                    best_match_word = align_word.word

            mapped_words.append(best_match_word)
            mapped_words_indices.append(best_match_idx if best_match_idx >= 0 else -1)

            if word_confidences is not None and best_match_idx >= 0 and best_match_idx < len(word_confidences):
                mapped_confidences.append(word_confidences[best_match_idx])
            else:
                mapped_confidences.append(1.0)

        real_and_transcribed_words = []
        real_and_transcribed_words_ipa = []
        for word_idx in range(len(words_real)):
            matched_word = mapped_words[word_idx] if word_idx < len(mapped_words) else '-'
            real_and_transcribed_words.append((words_real[word_idx], matched_word))
            real_phonemes = self._flatten_phonemes(self.ipa_converter.convertToPhonem(words_real[word_idx]))
            actual_phonemes = self._flatten_phonemes(self.ipa_converter.convertToPhonem(matched_word))
            real_and_transcribed_words_ipa.append((real_phonemes, actual_phonemes))

        return real_and_transcribed_words, real_and_transcribed_words_ipa, mapped_words_indices, mapped_confidences

    def getWordLocationsFromAlignment(self, alignment_result, mapped_words_indices) -> tuple:
        start_time = []
        end_time = []
        for word_idx in range(len(mapped_words_indices)):
            align_idx = mapped_words_indices[word_idx]
            if align_idx >= 0 and align_idx < len(alignment_result.words):
                w = alignment_result.words[align_idx]
                start_time.append(w.start)
                end_time.append(w.end)
            else:
                start_time.append(0.0)
                end_time.append(0.0)
        return ' '.join([str(t) for t in start_time]), ' '.join([str(t) for t in end_time])

    def matchSampleAndRecordedWords(self, real_text, recorded_transcript, word_confidences=None):
        words_estimated = recorded_transcript.split()

        if real_text is None:
            words_real = self.current_transcript[0].split()
        else:
            words_real = real_text.split()

        mapped_words, mapped_words_indices = wm.get_best_mapped_words(
            words_estimated, words_real)

        real_and_transcribed_words = []
        real_and_transcribed_words_ipa = []
        mapped_confidences = []
        for word_idx in range(len(words_real)):
            if word_idx >= len(mapped_words)-1:
                mapped_words.append('-')
            real_and_transcribed_words.append(
                (words_real[word_idx],    mapped_words[word_idx]))
            real_phonemes = self._flatten_phonemes(self.ipa_converter.convertToPhonem(words_real[word_idx]))
            actual_phonemes = self._flatten_phonemes(self.ipa_converter.convertToPhonem(mapped_words[word_idx]))
            real_and_transcribed_words_ipa.append((real_phonemes, actual_phonemes))
            if word_confidences is not None and word_idx < len(mapped_words_indices):
                asr_idx = mapped_words_indices[word_idx]
                if asr_idx < len(word_confidences):
                    mapped_confidences.append(word_confidences[asr_idx])
                else:
                    mapped_confidences.append(1.0)
            else:
                mapped_confidences.append(1.0)
        return real_and_transcribed_words, real_and_transcribed_words_ipa, mapped_words_indices, mapped_confidences

    def getPronunciationAccuracy(self, real_and_transcribed_words_ipa, mapped_confidences=None) -> float:
        current_words_pronunciation_accuracy = []
        word_lengths = []

        for idx, (reference_phonemes, hypothesis_phonemes) in enumerate(real_and_transcribed_words_ipa):
            if isinstance(reference_phonemes, str) and isinstance(hypothesis_phonemes, str):
                ref_clean = self.removePunctuation(reference_phonemes).lower()
                hyp_clean = self.removePunctuation(hypothesis_phonemes).lower()
                distance = int(WordMetrics.edit_distance_python(ref_clean, hyp_clean))
                word_len = len(ref_clean)
            else:
                distance = weighted_phoneme_edit_distance(reference_phonemes, hypothesis_phonemes, self._phoneme_costs)
                word_len = len(reference_phonemes)

            if word_len == 0:
                current_words_pronunciation_accuracy.append(100.0)
                word_lengths.append(0)
                continue

            word_lengths.append(word_len)
            score = max(0.0, (word_len - distance) / word_len * 100)

            if mapped_confidences is not None and idx < len(mapped_confidences):
                score = adjust_score_for_confidence(score, mapped_confidences[idx])

            current_words_pronunciation_accuracy.append(score)

        if sum(word_lengths) == 0:
            return 100.0, current_words_pronunciation_accuracy

        percentage_of_correct_pronunciations = (
            sum(s * l for s, l in zip(current_words_pronunciation_accuracy, word_lengths))
            / sum(word_lengths)
        )

        return np.round(percentage_of_correct_pronunciations), current_words_pronunciation_accuracy

    def removePunctuation(self, word: str) -> str:
        return ''.join([char for char in word if char not in punctuation])

    def getWordsPronunciationCategory(self, accuracies) -> list:
        categories = []

        for accuracy in accuracies:
            categories.append(
                self.getPronunciationCategoryFromAccuracy(accuracy))

        return categories

    def getPronunciationCategoryFromAccuracy(self, accuracy) -> int:
        return np.argmin(abs(self.categories_thresholds-accuracy))

    def preprocessAudio(self, audio: torch.tensor) -> torch.tensor:
        audio = audio-torch.mean(audio)
        audio = audio/torch.max(torch.abs(audio))
        return audio
