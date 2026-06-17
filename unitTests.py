# Force UTF-8 encoding for all file opens on Windows to avoid UnicodeDecodeErrors
import sys
if sys.platform.startswith('win'):
    import builtins
    import pathlib

    original_open = builtins.open
    def patched_open(*args, **kwargs):
        mode = kwargs.get('mode', args[1] if len(args) > 1 else 'r')
        if 'b' not in mode and 'encoding' not in kwargs:
            kwargs['encoding'] = 'utf-8'
        return original_open(*args, **kwargs)
    builtins.open = patched_open

    original_path_open = pathlib.Path.open
    def patched_path_open(self, *args, **kwargs):
        mode = kwargs.get('mode', args[0] if len(args) > 0 else 'r')
        if 'b' not in mode and 'encoding' not in kwargs:
            kwargs['encoding'] = 'utf-8'
        return original_path_open(self, *args, **kwargs)
    pathlib.Path.open = patched_path_open

import unittest

import ModelInterfaces
import lambdaGetSample
import RuleBasedModels
import epitran
import json
import pronunciationTrainer
from scoring.phoneme_distance import phoneme_edit_distance, word_pronunciation_score
from scoring.weighted_distance import load_phoneme_costs, weighted_phoneme_edit_distance, adjust_score_for_confidence
from alignment.whisperx_aligner import AlignmentResult, WordAlignment, CharAlignment
from prosody.prosody_analyzer import ProsodyAnalyzer, ProsodyResult
from scoring.phoneme_alignment import compute_alignment_path, PhonemeOp
from feedback.error_detector import detect_word_errors, detect_all_errors, WordErrors, DetectedError
from feedback.feedback_generator import FeedbackGenerator


def test_category(category: int, threshold_min: int, threshold_max: int):
    event = {'body': json.dumps({'category': category, 'language': 'en'})}
    for _ in range(1000):
        response = lambdaGetSample.lambda_handler(event, [])
        response_dict = json.loads(response)
        number_of_words = len(
            response_dict['real_transcript'][0].split())
        length_valid = number_of_words > threshold_min and number_of_words <= threshold_max
        if not length_valid:
            print('Category ', category,
                  ' had a sentence with length ', number_of_words)
            return False
    return True


class TestDataset(unittest.TestCase):

    def test_random_sentences(self):

        self.assertFalse(test_category(0, 0, 8))

    def test_easy_sentences(self):

        self.assertTrue(test_category(1, 0, 8))

    def test_normal_sentences(self):
        self.assertTrue(test_category(2, 8, 20))

    def test_hard_sentences(self):
        self.assertTrue(test_category(3, 20, 10000))


def check_phonem_converter(converter: ModelInterfaces.ITextToPhonemModel, input: str, expected_output):
    output = converter.convertToPhonem(input)

    is_correct = output == expected_output
    if not is_correct:
        print('Conversion from "', input, '" should be "',
              expected_output, '", but was "', output, '"')
    return is_correct


class TestPhonemConverter(unittest.TestCase):

    def test_english(self):
        phonem_converter = RuleBasedModels.get_phonem_converter('en')
        expected = [['HH', 'AH0', 'L', 'OW1'], ['DH', 'IH1', 'S'], ['IH1', 'Z'], ['AH0'], ['T', 'EH1', 'S', 'T']]
        self.assertTrue(check_phonem_converter(
            phonem_converter, 'Hello, this is a test', expected))

    def test_german(self):
        phonem_converter = RuleBasedModels.EpitranPhonemConverter(
            epitran.Epitran('deu-Latn'))

        self.assertTrue(check_phonem_converter(
            phonem_converter, 'Hallo, das ist ein Test', 'haloː, daːs ɪst aɪ̯n tɛst'))


trainer_SST_lambda = {}
trainer_SST_lambda['en'] = pronunciationTrainer.getTrainer("en")


class TestScore(unittest.TestCase):

    def test_exact_transcription(self):
        words_real = 'I have very good luck to be alive and healthy'

        real_and_transcribed_words, _, _, _ = trainer_SST_lambda['en'].matchSampleAndRecordedWords(
            words_real, words_real)

        pronunciation_accuracy, _ = trainer_SST_lambda['en'].getPronunciationAccuracy(
            real_and_transcribed_words)

        self.assertTrue(int(pronunciation_accuracy) == 100)

    def test_incorrect_transcription(self):
        words_real = 'I have very good luck to be alive and healthy'
        words_transcribed = 'I haf verry gud luk tu be aliv and helthy'

        real_and_transcribed_words, _, _, _ = trainer_SST_lambda['en'].matchSampleAndRecordedWords(
            words_real, words_transcribed)

        pronunciation_accuracy, _ = trainer_SST_lambda['en'].getPronunciationAccuracy(
            real_and_transcribed_words)
        self.assertTrue(int(pronunciation_accuracy) < 100)


class TestPhonemeDistance(unittest.TestCase):

    def test_identical_phonemes(self):
        ref = ["HH", "AH0", "L", "OW1"]
        hyp = ["HH", "AH0", "L", "OW1"]
        self.assertEqual(phoneme_edit_distance(ref, hyp), 0)
        result = word_pronunciation_score(ref, hyp)
        self.assertEqual(result["distance"], 0)
        self.assertAlmostEqual(result["score"], 100.0)

    def test_single_substitution(self):
        ref = ["TH", "IH", "NG", "K"]
        hyp = ["T", "IH", "NG", "K"]
        self.assertEqual(phoneme_edit_distance(ref, hyp), 1)
        result = word_pronunciation_score(ref, hyp)
        self.assertEqual(result["distance"], 1)
        self.assertAlmostEqual(result["score"], 75.0)

    def test_multi_character_phonemes_counted_as_one(self):
        ref = ["TH", "IH1", "S"]
        hyp = ["T", "IH1", "S"]
        self.assertEqual(phoneme_edit_distance(ref, hyp), 1)

    def test_completely_wrong(self):
        ref = ["HH", "AH0", "L", "OW1"]
        hyp = ["T", "IH1", "S", "T"]
        self.assertEqual(phoneme_edit_distance(ref, hyp), 4)
        result = word_pronunciation_score(ref, hyp)
        self.assertAlmostEqual(result["score"], 0.0)

    def test_empty_reference(self):
        ref = []
        hyp = ["T", "IH1"]
        self.assertEqual(phoneme_edit_distance(ref, hyp), 2)
        result = word_pronunciation_score(ref, hyp)
        self.assertAlmostEqual(result["score"], 100.0)

    def test_empty_hypothesis(self):
        ref = ["HH", "AH0", "L", "OW1"]
        hyp = []
        self.assertEqual(phoneme_edit_distance(ref, hyp), 4)
        result = word_pronunciation_score(ref, hyp)
        self.assertAlmostEqual(result["score"], 0.0)

    def test_both_empty(self):
        self.assertEqual(phoneme_edit_distance([], []), 0)
        result = word_pronunciation_score([], [])
        self.assertAlmostEqual(result["score"], 100.0)


class TestWeightedDistance(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.costs = load_phoneme_costs()

    def test_identical_phonemes_zero_cost(self):
        ref = ["HH", "AH0", "L", "OW1"]
        hyp = ["HH", "AH0", "L", "OW1"]
        self.assertAlmostEqual(weighted_phoneme_edit_distance(ref, hyp, self.costs), 0.0)

    def test_stress_variant_low_cost(self):
        ref = ["AH0", "AH1", "AH2"]
        hyp = ["AH1", "AH0", "AH2"]
        self.assertAlmostEqual(weighted_phoneme_edit_distance(ref, hyp, self.costs), 0.2, places=1)

    def test_voicing_pair_lower_cost(self):
        ref = ["T", "IH", "NG", "K"]
        hyp = ["D", "IH", "NG", "K"]
        self.assertAlmostEqual(weighted_phoneme_edit_distance(ref, hyp, self.costs), 0.3, places=1)

    def test_unrelated_phoneme_full_cost(self):
        ref = ["TH", "IH", "NG", "K"]
        hyp = ["M", "IH", "NG", "K"]
        self.assertAlmostEqual(weighted_phoneme_edit_distance(ref, hyp, self.costs), 1.0, places=1)

    def test_weighted_lower_than_uniform(self):
        ref = ["T", "IH", "NG", "K"]
        hyp = ["D", "IH", "NG", "K"]
        weighted = weighted_phoneme_edit_distance(ref, hyp, self.costs)
        uniform = phoneme_edit_distance(ref, hyp)
        self.assertLess(weighted, uniform)


class TestConfidenceWeighting(unittest.TestCase):

    def test_high_confidence_no_change(self):
        result = adjust_score_for_confidence(75.0, 1.0)
        self.assertAlmostEqual(result, 75.0)

    def test_low_confidence_reduces_penalty(self):
        result = adjust_score_for_confidence(75.0, 0.0)
        self.assertAlmostEqual(result, 100.0)

    def test_mid_confidence_partial_adjustment(self):
        result = adjust_score_for_confidence(75.0, 0.5)
        self.assertAlmostEqual(result, 87.5)

    def test_perfect_score_unchanged(self):
        result = adjust_score_for_confidence(100.0, 0.0)
        self.assertAlmostEqual(result, 100.0)


class TestAlignment(unittest.TestCase):

    def test_alignment_result_dataclass(self):
        from alignment.whisperx_aligner import AlignmentResult, WordAlignment, CharAlignment
        chars = [CharAlignment(char="h", start=0.1, end=0.15),
                 CharAlignment(char="i", start=0.15, end=0.2)]
        word = WordAlignment(word="hi", start=0.1, end=0.2, characters=chars)
        result = AlignmentResult(words=[word], language="en")
        self.assertEqual(len(result.words), 1)
        self.assertEqual(result.words[0].word, "hi")
        self.assertEqual(result.words[0].start, 0.1)
        self.assertEqual(result.words[0].end, 0.2)
        self.assertEqual(len(result.words[0].characters), 2)

    def test_alignment_result_empty(self):
        from alignment.whisperx_aligner import AlignmentResult
        result = AlignmentResult()
        self.assertEqual(len(result.words), 0)
        self.assertEqual(result.language, "en")

    def test_char_alignment_fields(self):
        from alignment.whisperx_aligner import CharAlignment
        c = CharAlignment(char="t", start=0.5, end=0.6)
        self.assertEqual(c.char, "t")
        self.assertAlmostEqual(c.start, 0.5)
        self.assertAlmostEqual(c.end, 0.6)

    def test_word_alignment_default_chars(self):
        from alignment.whisperx_aligner import WordAlignment
        w = WordAlignment(word="test", start=0.0, end=0.5)
        self.assertEqual(w.characters, [])


class TestProsody(unittest.TestCase):

    def test_prosody_result_dataclass(self):
        from prosody.prosody_analyzer import ProsodyResult
        r = ProsodyResult(speech_rate=4.5, speech_rate_score=90.0, prosody_score=85.0)
        self.assertAlmostEqual(r.speech_rate, 4.5)
        self.assertAlmostEqual(r.prosody_score, 85.0)
        self.assertEqual(r.pause_count, 0)

    def test_prosody_silence_returns_zeros(self):
        import torch
        from prosody.prosody_analyzer import ProsodyAnalyzer
        analyzer = ProsodyAnalyzer(sample_rate=16000)
        silence = torch.zeros(1, 1600)
        result = analyzer.analyze(silence)
        self.assertIsInstance(result, ProsodyResult)

    def test_prosody_with_synthetic_audio(self):
        import torch
        import numpy as np
        from prosody.prosody_analyzer import ProsodyAnalyzer
        sr = 16000
        t = np.linspace(0, 2.0, sr * 2)
        freq = 200 + 50 * np.sin(2 * np.pi * 3 * t)
        signal = np.sin(2 * np.pi * freq * t).astype(np.float32)
        audio = torch.tensor(signal).unsqueeze(0)

        analyzer = ProsodyAnalyzer(sample_rate=sr)
        result = analyzer.analyze(audio)
        self.assertIsInstance(result, ProsodyResult)
        self.assertGreaterEqual(result.pitch_mean, 0)

    def test_prosody_with_word_boundaries(self):
        import torch
        import numpy as np
        from prosody.prosody_analyzer import ProsodyAnalyzer
        sr = 16000
        t = np.linspace(0, 2.0, sr * 2)
        signal = np.sin(2 * np.pi * 200 * t).astype(np.float32)
        audio = torch.tensor(signal).unsqueeze(0)

        boundaries = [
            {"word": "hello", "start": 0.0, "end": 0.5},
            {"word": "world", "start": 0.6, "end": 1.0},
            {"word": "test", "start": 1.2, "end": 1.5},
        ]
        analyzer = ProsodyAnalyzer(sample_rate=sr)
        result = analyzer.analyze(audio, word_boundaries=boundaries)
        self.assertIsInstance(result, ProsodyResult)
        self.assertGreaterEqual(result.speech_rate, 0)


class TestPhonemeAlignment(unittest.TestCase):

    def test_identical_phonemes(self):
        ref = ["TH", "R", "IH1"]
        hyp = ["TH", "R", "IH1"]
        costs = load_phoneme_costs()
        ops = compute_alignment_path(ref, hyp, costs)
        self.assertTrue(all(op.op == "match" for op in ops))
        self.assertEqual(len(ops), 3)

    def test_single_substitution(self):
        ref = ["TH", "R", "IH1"]
        hyp = ["T", "R", "IH1"]
        costs = load_phoneme_costs()
        ops = compute_alignment_path(ref, hyp, costs)
        subs = [op for op in ops if op.op == "substitute"]
        matches = [op for op in ops if op.op == "match"]
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0].ref, "TH")
        self.assertEqual(subs[0].hyp, "T")
        self.assertEqual(len(matches), 2)

    def test_deletion(self):
        ref = ["T", "R", "IH1"]
        hyp = ["T", "IH1"]
        costs = load_phoneme_costs()
        ops = compute_alignment_path(ref, hyp, costs)
        deletes = [op for op in ops if op.op == "delete"]
        self.assertEqual(len(deletes), 1)
        self.assertEqual(deletes[0].ref, "R")

    def test_insertion(self):
        ref = ["T", "IH1"]
        hyp = ["T", "B", "IH1"]
        costs = load_phoneme_costs()
        ops = compute_alignment_path(ref, hyp, costs)
        inserts = [op for op in ops if op.op == "insert"]
        self.assertEqual(len(inserts), 1)
        self.assertEqual(inserts[0].hyp, "B")


class TestErrorDetector(unittest.TestCase):

    def test_no_errors(self):
        ref = ["HH", "AH0", "L", "OW1"]
        hyp = ["HH", "AH0", "L", "OW1"]
        result = detect_word_errors("hello", ref, hyp)
        self.assertTrue(result.is_correct)
        self.assertEqual(len(result.errors), 0)
        self.assertAlmostEqual(result.score, 100.0)

    def test_substitution_detected(self):
        ref = ["TH", "R", "IH1"]
        hyp = ["T", "R", "IH1"]
        result = detect_word_errors("three", ref, hyp)
        self.assertFalse(result.is_correct)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0].error_type, "substitution")
        self.assertEqual(result.errors[0].expected, "TH")
        self.assertEqual(result.errors[0].actual, "T")

    def test_deletion_detected(self):
        ref = ["T", "R", "IH1"]
        hyp = ["T", "IH1"]
        result = detect_word_errors("tree", ref, hyp)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0].error_type, "deletion")
        self.assertEqual(result.errors[0].expected, "R")

    def test_insertion_detected(self):
        ref = ["T", "IH1"]
        hyp = ["T", "B", "IH1"]
        result = detect_word_errors("tip", ref, hyp)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0].error_type, "insertion")
        self.assertEqual(result.errors[0].actual, "B")

    def test_multiple_errors(self):
        ref = ["TH", "R", "IH1"]
        hyp = ["S", "L", "IH1"]
        result = detect_word_errors("three", ref, hyp)
        self.assertEqual(len(result.errors), 2)

    def test_detect_all_errors(self):
        ipa_pairs = [
            (["TH", "R", "IH1"], ["T", "R", "IH1"]),
            (["HH", "EH1", "L"], ["HH", "EH1", "L"]),
        ]
        scores = [67.0, 100.0]
        results = detect_all_errors(ipa_pairs, word_scores=scores)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(results[0].errors), 1)
        self.assertEqual(len(results[1].errors), 0)

    def test_severity_scale(self):
        costs = load_phoneme_costs()
        ref = ["TH", "IH", "NG", "K"]
        hyp = ["T", "IH", "NG", "K"]
        result = detect_word_errors("think", ref, hyp, costs)
        self.assertGreater(result.errors[0].severity, 0.0)


class TestFeedbackGenerator(unittest.TestCase):

    def setUp(self):
        self.gen = FeedbackGenerator()

    def test_no_errors_positive_feedback(self):
        we = WordErrors(word="hello", score=100.0, errors=[], is_correct=True)
        fb = self.gen.generate_word_feedback(we)
        self.assertEqual(fb["feedback"], "Great pronunciation!")
        self.assertEqual(len(fb["errors"]), 0)

    def test_substitution_feedback(self):
        we = WordErrors(word="three", score=67.0, errors=[
            DetectedError(error_type="substitution", expected="TH", actual="T", position=0, severity=1.0)
        ], is_correct=False)
        fb = self.gen.generate_word_feedback(we)
        self.assertIn("TH", fb["feedback"])
        self.assertIn("T", fb["feedback"])
        self.assertGreater(len(fb["feedback"]), 10)

    def test_deletion_feedback(self):
        we = WordErrors(word="tree", score=67.0, errors=[
            DetectedError(error_type="deletion", expected="R", actual="", position=1, severity=1.0)
        ], is_correct=False)
        fb = self.gen.generate_word_feedback(we)
        self.assertIn("R", fb["feedback"])
        self.assertIn("missing", fb["feedback"].lower())

    def test_multiple_errors_feedback(self):
        we = WordErrors(word="three", score=33.0, errors=[
            DetectedError(error_type="substitution", expected="TH", actual="S", position=0, severity=0.8),
            DetectedError(error_type="deletion", expected="R", actual="", position=1, severity=1.0),
        ], is_correct=False)
        fb = self.gen.generate_word_feedback(we)
        self.assertGreater(len(fb["feedback"]), 20)

    def test_generate_feedback_batch(self):
        word_errors = [
            WordErrors(word="hello", score=100.0, errors=[], is_correct=True),
            WordErrors(word="three", score=67.0, errors=[
                DetectedError(error_type="substitution", expected="TH", actual="T", position=0, severity=1.0)
            ], is_correct=False),
        ]
        feedback = self.gen.generate_feedback(word_errors)
        self.assertEqual(len(feedback), 2)
        self.assertEqual(feedback[0]["feedback"], "Great pronunciation!")
        self.assertIn("TH", feedback[1]["feedback"])


if __name__ == '__main__':
    unittest.main()
