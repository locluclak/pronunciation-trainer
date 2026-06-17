# Phase 4: Weighted Phoneme Scoring + Confidence-Aware Scoring

## Objective

Replace uniform-cost phoneme scoring with linguistically meaningful weighted scoring (similar sounds get lower penalties), and reduce false penalties caused by ASR errors using word-level confidence scores from Faster-Whisper.

---

## Exit Criteria

1. `weighted_phoneme_edit_distance()` uses phoneme similarity costs — similar phonemes (TH→T) get lower penalties than unrelated ones (TH→M)
2. `adjust_score_for_confidence()` scales per-word scores based on ASR word confidence
3. Faster-Whisper word-level `.probability` is extracted and threaded through the pipeline
4. `getPronunciationAccuracy()` uses weighted distance + confidence adjustment when data is provided
5. German path (Epitran, returns IPA string) unchanged — character-level scoring, no weighting
6. Existing API response format preserved; new `word_confidences` field added to result
7. All 15 existing unit tests pass
8. New unit tests for weighted distance and confidence weighting pass

---

## Files to Create

| File | Description |
|------|-------------|
| `scoring/phoneme_costs.json` | ARPABET phoneme substitution costs (JSON dict of `"A:B"` → float) |
| `scoring/weighted_distance.py` | `weighted_phoneme_edit_distance()` + `adjust_score_for_confidence()` |

## Files to Modify

| File | Change |
|------|--------|
| `speech/faster_whisper_wrapper.py` | Extract `w.probability` into word_location dicts as `"confidence"` key |
| `ModelInterfaces.py` | Add `getWordConfidences()` method to `IASRModel` interface |
| `pronunciationTrainer.py` | Pass confidences through pipeline, call weighted scoring + confidence adjustment |
| `lambdaSpeechToScore.py` | Include `word_confidences` in API response |
| `unitTests.py` | Add `TestWeightedDistance` (5 tests) + `TestConfidenceWeighting` (4 tests) |

## Files NOT Modified

`scoring/phoneme_distance.py`, `scoring/__init__.py`, `lambdaGetSample.py`, `WordMetrics.py`, `WordMatching.py`, `phonemes/*`, `requirements.txt` (no new dependencies)

---

## Part 1: Weighted Phoneme Scoring

### `scoring/phoneme_costs.json`

A JSON object mapping `"PHONEME_A:PHONEME_B"` → cost (float 0.0–1.0). Keys are unordered pairs. Missing pairs default to 1.0 (full cost).

**Cost categories:**

| Category | Cost | Examples |
|----------|------|---------|
| Identical | 0.0 | `"T:T"`, `"S:S"` |
| Stress variants (same vowel) | 0.1 | `"AH0:AH1"`, `"IH0:IH1"` |
| Voicing pairs (same place+ manner) | 0.3 | `"P:B"`, `"T:D"`, `"K:G"`, `"F:V"`, `"S:Z"`, `"SH:ZH"`, `"TH:DH"`, `"CH:JH"` |
| Similar manner, different place | 0.5 | `"T:K"`, `"P:T"`, `"P:K"`, `"D:G"`, `"S:SH"`, `"N:NG"`, `"F:TH"`, `"V:DH"`, `"Z:ZH"`, `"F:S"`, `"V:Z"` |
| Similar vowels | 0.3 | `"IY:IH"`, `"UW:UH"`, `"EH:AE"`, `"AH:ER"` |
| Different everything | 1.0 | (default for any pair not listed) |

### `scoring/weighted_distance.py`

#### Function: `load_phoneme_costs(costs_path=None) -> dict`

Loads JSON, returns dict mapping `frozenset({A, B})` → float cost. Caches in module-level variable.

#### Function: `get_substitution_cost(phoneme_a, phoneme_b, costs) -> float`

Returns 0.0 if identical, looked-up cost if pair found, 1.0 otherwise.

#### Function: `weighted_phoneme_edit_distance(reference, hypothesis, costs) -> float`

Same DP structure as `phoneme_edit_distance()` but with variable substitution costs. Insertion/deletion cost 1.0 each. Returns float.

#### Function: `adjust_score_for_confidence(score, confidence) -> float`

Formula: `score + (100 - score) * (1 - confidence)`
- confidence=1.0 → score unchanged
- confidence=0.0 → score=100.0 (no penalty)

---

## Part 2: ASR Confidence Extraction

### `speech/faster_whisper_wrapper.py`

- In `processAudio()`: add `"confidence": w.probability` to each word dict
- New method `getWordConfidences()` → returns list of float probabilities

### `ModelInterfaces.py`

- Add `getWordConfidences()` abstract method to `IASRModel`

---

## Part 3: Pipeline Integration

### `pronunciationTrainer.py`

1. Import `load_phoneme_costs`, `weighted_phoneme_edit_distance`, `adjust_score_for_confidence`
2. `__init__()`: load phoneme costs via `self._phoneme_costs = load_phoneme_costs()`
3. `getAudioTranscript()`: also return `self.asr_model.getWordConfidences()`
4. `matchSampleAndRecordedWords()`: accept `word_confidences`, map to reference words via `mapped_words_indices`, return mapped confidences
5. `processAudioForGivenText()`: thread confidences through, add `word_confidences` to result dict
6. `getPronunciationAccuracy()`: accept optional `mapped_confidences`, use `weighted_phoneme_edit_distance()` for ARPABET path, apply `adjust_score_for_confidence()` per word

---

## Part 4: API Response

### `lambdaSpeechToScore.py`

Add to response: `'word_confidences': ' '.join([f"{c:.2f}" for c in result['word_confidences']])`

---

## Part 5: Tests

### `TestWeightedDistance` (5 tests)

1. `test_identical_phonemes_zero_cost`
2. `test_stress_variant_low_cost`
3. `test_voicing_pair_lower_cost`
4. `test_unrelated_phoneme_full_cost`
5. `test_weighted_lower_than_uniform`

### `TestConfidenceWeighting` (4 tests)

1. `test_high_confidence_no_change`
2. `test_low_confidence_reduces_penalty`
3. `test_mid_confidence_partial_adjustment`
4. `test_perfect_score_unchanged`

---

## Edge Cases

- German path unchanged (character-level, no weighting)
- `mapped_confidences` length mismatch → default 1.0 for missing entries
- Weighted distance returns float (not int)
- Empty phoneme lists → word_len == 0 guard returns 100.0
- `phoneme_costs.json` missing pairs → default 1.0 (graceful degradation)
- Overall score uses weighted mean of per-word scores instead of raw mismatch aggregation
