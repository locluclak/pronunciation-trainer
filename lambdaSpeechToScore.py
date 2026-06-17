
import torch
import json
import numpy as np
import os
import WordMatching as wm
import utilsFileIO
import pronunciationTrainer
import base64
from phonemes.arpabet_to_ipa import phonemes_to_ipa
import time
import audioread
from torchaudio.transforms import Resample
import io
import tempfile


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)

trainer_SST_lambda = {}
transform = Resample(orig_freq=48000, new_freq=16000)


def _get_trainer(language):
    if language not in trainer_SST_lambda:
        trainer_SST_lambda[language] = pronunciationTrainer.getTrainer(language)
    return trainer_SST_lambda[language]


def lambda_handler(event, context):

    data = json.loads(event['body'])

    real_text = data['title']
    if isinstance(real_text, list):
        real_text = ' '.join(str(t) for t in real_text)
    file_bytes = base64.b64decode(
        data['base64Audio'][22:].encode('utf-8'))
    language = data['language']

    if len(real_text) == 0:
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Headers': '*',
                'Access-Control-Allow-Credentials': "true",
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'OPTIONS,POST,GET'
            },
            'body': ''
        }

    tmp = tempfile.NamedTemporaryFile(suffix=".ogg", delete=False)
    tmp_name = tmp.name

    try:
        tmp.write(file_bytes)
        tmp.flush()

        tmp.close()

        signal, fs = audioread_load(tmp_name)

    finally:

        os.remove(tmp_name)

    signal = transform(torch.Tensor(signal)).unsqueeze(0)

    result = _get_trainer(language).processAudioForGivenText(
        signal, real_text, language=language)

    start = time.time()
    real_transcripts_ipa = ' '.join(
        [phonemes_to_ipa(word[0]) for word in result['real_and_transcribed_words_ipa']])
    matched_transcripts_ipa = ' '.join(
        [phonemes_to_ipa(word[1]) for word in result['real_and_transcribed_words_ipa']])

    real_transcripts = ' '.join(
        [word[0] for word in result['real_and_transcribed_words']])
    matched_transcripts = ' '.join(
        [word[1] for word in result['real_and_transcribed_words']])

    words_real = real_transcripts.lower().split()
    mapped_words = matched_transcripts.split()

    is_letter_correct_all_words = ''
    for idx, word_real in enumerate(words_real):

        mapped_letters, mapped_letters_indices = wm.get_best_mapped_words(
            mapped_words[idx], word_real)

        is_letter_correct = wm.getWhichLettersWereTranscribedCorrectly(
            word_real, mapped_letters)

        is_letter_correct_all_words += ''.join([str(is_correct)
                                                for is_correct in is_letter_correct]) + ' '

    pair_accuracy_category = ' '.join(
        [str(category) for category in result['pronunciation_categories']])

    print('Time to post-process results: ', str(time.time()-start))

    word_scores_list = []
    for idx, wf in enumerate(result['word_feedback']):
        actual_word = result['real_and_transcribed_words'][idx][0] if idx < len(result['real_and_transcribed_words']) else wf["word"]
        ws_entry = {
            "word": actual_word,
            "score": round(wf["score"], 1),
            "category": result['pronunciation_categories'][idx] if idx < len(result['pronunciation_categories']) else 0,
            "expected_phonemes": phonemes_to_ipa(result['real_and_transcribed_words_ipa'][idx][0]) if idx < len(result['real_and_transcribed_words_ipa']) else '',
            "actual_phonemes": phonemes_to_ipa(result['real_and_transcribed_words_ipa'][idx][1]) if idx < len(result['real_and_transcribed_words_ipa']) else '',
            "errors": wf["errors"],
            "feedback": wf["feedback"],
        }
        word_scores_list.append(ws_entry)

    prosody = result.get('prosody')
    prosody_dict = {}
    fluency = 50.0
    if prosody:
        prosody_dict = {
            "speech_rate": prosody.speech_rate,
            "speech_rate_score": prosody.speech_rate_score,
            "pause_count": prosody.pause_count,
            "pause_ratio": prosody.pause_ratio,
            "pause_score": prosody.pause_score,
            "pitch_mean": prosody.pitch_mean,
            "pitch_std": prosody.pitch_std,
            "pitch_range": prosody.pitch_range,
            "pitch_score": prosody.pitch_score,
            "rhythm_score": prosody.rhythm_score,
            "prosody_score": prosody.prosody_score,
        }
        fluency = result.get('fluency', 50.0)

    overall = {
        "pronunciation": int(result['pronunciation_accuracy']),
        "fluency": round(fluency, 1),
        "prosody": prosody_dict.get("prosody_score", 50.0),
        "completeness": result.get('completeness', 100.0),
    }

    alignment = result.get('alignment_result')
    word_boundaries = []
    if alignment and alignment.words:
        for w in alignment.words:
            word_boundaries.append({
                "word": w.word,
                "start": round(w.start, 3),
                "end": round(w.end, 3),
            })

    res = {'real_transcript': result['recording_transcript'],
           'ipa_transcript': result['recording_ipa'],
           'pronunciation_accuracy': str(int(result['pronunciation_accuracy'])),
           'real_transcripts': real_transcripts, 'matched_transcripts': matched_transcripts,
           'real_transcripts_ipa': real_transcripts_ipa, 'matched_transcripts_ipa': matched_transcripts_ipa,
           'pair_accuracy_category': pair_accuracy_category,
           'start_time': result['start_time'],
           'end_time': result['end_time'],
           'is_letter_correct_all_words': is_letter_correct_all_words,
           'word_confidences': ' '.join([f"{c:.2f}" for c in result['word_confidences']]),
           'overall': overall,
           'word_scores': word_scores_list,
           'prosody': prosody_dict,
           'word_boundaries': word_boundaries}

    return json.dumps(res, cls=NumpyEncoder)




def audioread_load(path, offset=0.0, duration=None, dtype=np.float32):
    """Load an audio buffer using audioread.

    This loads one block at a time, and then concatenates the results.
    """

    y = []
    with audioread.audio_open(path) as input_file:
        sr_native = input_file.samplerate
        n_channels = input_file.channels

        s_start = int(np.round(sr_native * offset)) * n_channels

        if duration is None:
            s_end = np.inf
        else:
            s_end = s_start + \
                (int(np.round(sr_native * duration)) * n_channels)

        n = 0

        for frame in input_file:
            frame = buf_to_float(frame, dtype=dtype)
            n_prev = n
            n = n + len(frame)

            if n < s_start:
                # offset is after the current frame
                # keep reading
                continue

            if s_end < n_prev:
                # we're off the end.  stop reading
                break

            if s_end < n:
                # the end is in this frame.  crop.
                frame = frame[: s_end - n_prev]

            if n_prev <= s_start <= n:
                # beginning is in this frame
                frame = frame[(s_start - n_prev):]

            # tack on the current frame
            y.append(frame)

    if y:
        y = np.concatenate(y)
        if n_channels > 1:
            y = y.reshape((-1, n_channels)).T
    else:
        y = np.empty(0, dtype=dtype)

    return y, sr_native

# From Librosa


def buf_to_float(x, n_bytes=2, dtype=np.float32):
    """Convert an integer buffer to floating point values.
    This is primarily useful when loading integer-valued wav data
    into numpy arrays.

    Parameters
    ----------
    x : np.ndarray [dtype=int]
        The integer-valued data buffer

    n_bytes : int [1, 2, 4]
        The number of bytes per sample in ``x``

    dtype : numeric type
        The target output type (default: 32-bit float)

    Returns
    -------
    x_float : np.ndarray [dtype=float]
        The input data buffer cast to floating point
    """

    # Invert the scale of the data
    scale = 1.0 / float(1 << ((8 * n_bytes) - 1))

    # Construct the format string
    fmt = "<i{:d}".format(n_bytes)

    # Rescale and format the data buffer
    return scale * np.frombuffer(x, fmt).astype(dtype)
