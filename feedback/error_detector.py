
from dataclasses import dataclass, field
from typing import List

from scoring.phoneme_alignment import compute_alignment_path
from scoring.weighted_distance import load_phoneme_costs


@dataclass
class DetectedError:
    error_type: str
    expected: str
    actual: str
    position: int
    severity: float


@dataclass
class WordErrors:
    word: str
    score: float
    errors: List[DetectedError] = field(default_factory=list)
    is_correct: bool = True


def _severity_from_cost(cost):
    if cost <= 0.1:
        return 0.0
    elif cost <= 0.3:
        return 0.3
    elif cost <= 0.5:
        return 0.6
    elif cost < 1.0:
        return 0.8
    return 1.0


def detect_word_errors(word, reference_phonemes, hypothesis_phonemes, costs=None):
    if costs is None:
        costs = load_phoneme_costs()

    if not isinstance(reference_phonemes, list) or not isinstance(hypothesis_phonemes, list):
        if reference_phonemes == hypothesis_phonemes:
            return WordErrors(word=word, score=100.0, errors=[], is_correct=True)
        return WordErrors(word=word, score=0.0, errors=[
            DetectedError(error_type="substitution", expected=str(reference_phonemes),
                          actual=str(hypothesis_phonemes), position=0, severity=1.0)
        ], is_correct=False)

    if len(reference_phonemes) == 0 and len(hypothesis_phonemes) == 0:
        return WordErrors(word=word, score=100.0, errors=[], is_correct=True)

    if len(reference_phonemes) == 0:
        return WordErrors(word=word, score=0.0, errors=[
            DetectedError(error_type="insertion", expected="", actual=hyp, position=0, severity=1.0)
            for hyp in hypothesis_phonemes
        ], is_correct=False)

    word_len = len(reference_phonemes)
    score = max(0.0, (word_len - sum(1 for op in compute_alignment_path(reference_phonemes, hypothesis_phonemes, costs) if op.op != "match")) / word_len * 100) if word_len > 0 else 100.0

    ops = compute_alignment_path(reference_phonemes, hypothesis_phonemes, costs)

    errors = []
    ref_pos = 0
    for op in ops:
        if op.op == "match":
            ref_pos += 1
        elif op.op == "substitute":
            errors.append(DetectedError(
                error_type="substitution",
                expected=op.ref,
                actual=op.hyp,
                position=ref_pos,
                severity=_severity_from_cost(op.cost),
            ))
            ref_pos += 1
        elif op.op == "delete":
            errors.append(DetectedError(
                error_type="deletion",
                expected=op.ref,
                actual="",
                position=ref_pos,
                severity=1.0,
            ))
            ref_pos += 1
        elif op.op == "insert":
            errors.append(DetectedError(
                error_type="insertion",
                expected="",
                actual=op.hyp,
                position=ref_pos,
                severity=1.0,
            ))

    is_correct = score >= 80.0

    return WordErrors(word=word, score=score, errors=errors, is_correct=is_correct)


def detect_all_errors(real_and_transcribed_words_ipa, word_scores=None, costs=None):
    if costs is None:
        costs = load_phoneme_costs()

    results = []
    for idx, (reference_phonemes, hypothesis_phonemes) in enumerate(real_and_transcribed_words_ipa):
        word = ""
        score = 100.0
        if word_scores is not None and idx < len(word_scores):
            score = word_scores[idx]

        if isinstance(reference_phonemes, list) and len(reference_phonemes) > 0:
            word = "".join(reference_phonemes)
        elif isinstance(reference_phonemes, str):
            word = reference_phonemes

        word_errors = detect_word_errors(word, reference_phonemes, hypothesis_phonemes, costs)
        word_errors.score = score
        word_errors.is_correct = score >= 80.0
        results.append(word_errors)

    return results
