# Phase 2: Replace eng_to_ipa with CMUdict + G2P

## Objective
Replace the `eng_to_ipa` IPA string output with ARPABET phoneme token lists using CMUdict (primary) and `g2p-en` (fallback). This enables token-level phoneme scoring in Phase 3.

---

## Current State Summary

| Aspect | Current |
|---|---|
| English G2P | `eng_to_ipa.convert(str)` → flat IPA string like `'hɛˈloʊ, ðɪs ɪz ə tɛst'` |
| German G2P | `epitran.transliterate(str)` → flat IPA string like `'haloː, daːs ɪst aɪ̯n tɛst'` |
| Interface | `ITextToPhonemModel.convertToPhonem(str) -> str` |
| IPA usage | **Display only** — sent to frontend, NOT used for scoring |
| Scoring | Character-level Levenshtein on **plain text** words (not IPA) |
| `eng_to_ipa` call site | Single import in `RuleBasedModels.py:5`, single call at line 38 |

---

## Key Design Decisions

1. **Return type changes from `str` to `List[List[str]]`**: The `convertToPhonem` method will return `[['HH', 'AH0', 'L', 'OW1'], ['W', 'ER1', 'L', 'D']]` instead of `'hɛloʊ wɜːrld'`. The interface in `ModelInterfaces.py` is not type-enforced at runtime, so the abstract method signature can stay as-is while concrete implementations return the new format.

2. **German path unchanged**: Only the English `EngPhonemConverter` is replaced. `EpitranPhonemConverter` stays as-is (returns IPA string). The downstream code must handle both return types.

3. **IPA display preserved via ARPABET-to-IPA conversion**: The frontend currently shows IPA. A utility function will convert ARPABET tokens back to IPA Unicode for display, so the frontend format doesn't break.

4. **CMUdict primary, g2p-en fallback**: CMUdict is fast and deterministic. `g2p-en` handles unknown/misspelled words via its neural model.

5. **NLTK data download**: `g2p-en` requires `cmudict`, `averaged_perceptron_tagger`, and `averaged_perceptron_tagger_eng`. These must be downloaded at setup time.

---

## Files to Create

### 1. `phonemes/__init__.py`
Empty package init.

### 2. `phonemes/normalizer.py`
**Purpose**: Clean and normalize input text before phoneme lookup.

**Class**: `TextNormalizer`

**Methods**:
```python
def normalize(self, text: str) -> str:
    # Lowercase the text
    # Strip punctuation from edges of each word
    # Collapse multiple whitespace
    # Return cleaned string

def normalize_word(self, word: str) -> str:
    # Lowercase
    # Strip surrounding punctuation (keep internal hyphens)
    # Return cleaned word
```

### 3. `phonemes/phoneme_converter.py`
**Purpose**: Convert text to ARPABET phoneme token lists using CMUdict + g2p-en.

**Class**: `CMUDictPhonemeConverter`

**Constructor**:
```python
def __init__(self):
    import nltk
    nltk.download('cmudict', quiet=True)
    nltk.download('averaged_perceptron_tagger', quiet=True)
    nltk.download('averaged_perceptron_tagger_eng', quiet=True)
    from nltk.corpus import cmudict
    self._cmudict = cmudict.dict()
    self._g2p = None  # Lazy-load g2p-en
    self._normalizer = TextNormalizer()
```

**Method** `convertToPhonem(self, sentence: str) -> List[List[str]]`:
```
1. Split sentence into words
2. For each word:
   a. Normalize: lowercase, strip punctuation
   b. CMUdict lookup: if word in self._cmudict, return first pronunciation
   c. G2P fallback: if not in CMUdict, lazy-load g2p-en, call g2p(word)
   d. Clean g2p output: remove space tokens, strip stress markers if desired
3. Return list of phoneme token lists
```

**Method** `convertWordToPhonem(self, word: str) -> List[str]`:
- Same as above but for a single word
- Returns one phoneme token list

### 4. `phonemes/arpabet_to_ipa.py`
**Purpose**: ARPABET-to-IPA mapping table and conversion function.

**Content**: A dictionary mapping ARPABET symbols (with stress numbers) to IPA Unicode characters, plus:
```python
def convert(phonemes: List[str]) -> str:
    # Join phonemes into IPA string

def sentence_convert(phoneme_lists: List[List[str]]) -> str:
    # Convert each word's phonemes to IPA, join with spaces
```

---

## Files to Modify

### 5. `RuleBasedModels.py`
- Remove `import eng_to_ipa` (line 5)
- Remove `EngPhonemConverter` class (lines 33-40)
- Add import: `from phonemes.phoneme_converter import CMUDictPhonemeConverter`
- Update `get_phonem_converter` for English to use `CMUDictPhonemeConverter()`

### 6. `pronunciationTrainer.py`
- Handle new `List[List[str]]` return type from `convertToPhonem`
- Convert phoneme lists to IPA string for display using `sentence_convert()`
- Update `matchSampleAndRecordedWords` to handle both IPA string (German) and phoneme list (English)

### 7. `lambdaSpeechToScore.py`
- Serialize phoneme lists for IPA display fields
- Join with spaces: `' '.join([' '.join(phonemes) for phonemes in word_phonemes])`

### 8. `lambdaGetSample.py`
- Convert phoneme lists to IPA string for response using `sentence_convert()`

### 9. `requirements.txt`
- Add `g2p-en` and `nltk`

### 10. `unitTests.py`
- Update `test_english` expected output to `[['HH', 'AH0', 'L', 'OW1'], ...]` format
- German test stays unchanged
- Update helper to handle both return types

---

## Execution Order

1. Create `phonemes/` package
2. Update `RuleBasedModels.py`
3. Update `pronunciationTrainer.py`
4. Update `lambdaSpeechToScore.py`
5. Update `lambdaGetSample.py`
6. Update `requirements.txt`
7. Update `unitTests.py`
8. Run all unit tests

---

## Exit Criteria

- [ ] All words produce phoneme token lists (ARPABET format)
- [ ] Unknown words use g2p-en fallback
- [ ] IPA strings removed from scoring path
- [ ] Frontend IPA display still works (ARPABET→IPA conversion)
- [ ] `eng_to_ipa` import removed from codebase
- [ ] All 8 existing unit tests pass
- [ ] German path (Epitran) unchanged

---

## Known Risks

1. **g2p-en NLTK compatibility**: Requires specific NLTK data packages. Must download at init time.
2. **ARPABET stress markers**: CMUdict includes stress numbers (0, 1, 2) on vowels. Kept for now.
3. **Punctuation handling**: Normalizer strips punctuation before lookup. Phoneme lists won't contain punctuation tokens.
4. **German return type mismatch**: `EpitranPhonemConverter` still returns `str`. Downstream code handles both types.
