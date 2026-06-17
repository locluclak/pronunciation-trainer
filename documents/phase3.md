# Phase 3: Token-Based Phoneme Scoring

## Objective

Replace character-level Levenshtein scoring on text strings with token-level phoneme scoring on ARPABET token lists.

---

## Exit Criteria

1. `getPronunciationAccuracy()` operates on ARPABET token lists, not text strings
2. Multi-character phonemes (`"TH"`, `"NG"`, `"SH"`) scored as single units
3. Per-word accuracy uses phoneme-level edit distance
4. Overall accuracy aggregates correctly across all words
5. German path (Epitran, returns IPA string) unchanged
6. All existing unit tests pass
7. New unit tests for phoneme distance pass

---

## Files to Create

| File | Description |
|------|-------------|
| `scoring/__init__.py` | Empty package init |
| `scoring/phoneme_distance.py` | `phoneme_edit_distance()` + `word_pronunciation_score()` |

## Files to Modify

| File | Description |
|------|-------------|
| `pronunciationTrainer.py` | Import scoring functions, rewrite `getPronunciationAccuracy()`, change call site |
| `unitTests.py` | Add `TestPhonemeDistance` class (7 tests) |

## Files NOT Modified

`lambdaSpeechToScore.py`, `lambdaGetSample.py`, `WordMetrics.py`, `WordMatching.py`, `phonemes/*`, `requirements.txt`

---

## Edge Cases

- German path: `_flatten_phonemes()` returns IPA string. `isinstance()` check falls back to character-level scoring.
- `phoneme_edit_distance()` returns plain `int`, not `np.float64`.
- Stress markers: `"AH0"` vs `"AH1"` = 1 edit (correct — different stress).
- Empty phoneme lists: `word_len == 0` guard returns 100.0, no division by zero.
- Word alignment unchanged: `WordMatching.get_word_distance_matrix()` stays character-level.
