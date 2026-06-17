# Phase 8: Error Detection

## Objective

Identify pronunciation mistakes at the phoneme level. For each word, detect exactly which phonemes were mispronounced, and classify each error as substitution, deletion, or insertion.

## Motivation

Current scoring only returns a numeric accuracy per word. Users need to know *which* phonemes they got wrong and *how* (e.g., "TH sounded like T"). Error detection provides the foundation for Phase 9 (feedback generation).

## Create

```text
feedback/
├── __init__.py
└── error_detector.py
```

Also add alignment path tracing to:

```text
scoring/
└── phoneme_alignment.py   (NEW — extract alignment path from DP matrix)
```

## Data Structures

### PhonemeAlignment (from scoring/phoneme_alignment.py)

```python
@dataclass
class PhonemeOp:
    op: str            # "match", "substitute", "insert", "delete"
    ref: str           # reference phoneme (or "" for insert)
    hyp: str           # hypothesis phoneme (or "" for delete)
    cost: float        # cost of this operation
```

### DetectedError (from feedback/error_detector.py)

```python
@dataclass
class DetectedError:
    error_type: str        # "substitution", "deletion", "insertion"
    expected: str          # reference phoneme (e.g., "TH")
    actual: str            # hypothesis phoneme (e.g., "T") or "" for deletion
    position: int          # index in reference phoneme list
    severity: float        # 0.0 (minor) to 1.0 (severe) based on phoneme cost
```

### WordErrors (from feedback/error_detector.py)

```python
@dataclass
class WordErrors:
    word: str                    # reference word
    score: float                 # per-word pronunciation score (0-100)
    errors: List[DetectedError]  # list of detected errors
    is_correct: bool             # True if score >= 80
```

## Functions

### scoring/phoneme_alignment.py

```python
def compute_alignment_path(reference, hypothesis, costs) -> List[PhonemeOp]:
    """
    Trace back through the DP matrix to recover the alignment path.
    Returns list of PhonemeOp in order (ref position order).
    
    Uses same cost structure as weighted_phoneme_edit_distance:
    - Match: cost 0
    - Substitute: cost from phoneme_costs.json
    - Insert: cost 1.0
    - Delete: cost 1.0
    """
```

### feedback/error_detector.py

```python
def detect_word_errors(word: str, reference_phonemes, hypothesis_phonemes, costs) -> WordErrors:
    """
    Detect phoneme-level errors for a single word.
    Returns WordErrors with list of DetectedError.
    """

def detect_all_errors(real_and_transcribed_words_ipa, phoneme_costs) -> List[WordErrors]:
    """
    Detect errors for all words in the utterance.
    Returns list of WordErrors, one per reference word.
    """
```

## Error Severity

Severity is based on the substitution cost from `phoneme_costs.json`:

| Cost Range | Severity | Label |
|---|---|---|
| 0.0 - 0.1 | 0.0 | Stress variant (minor) |
| 0.1 - 0.3 | 0.3 | Similar sound (e.g., voicing pair) |
| 0.3 - 0.5 | 0.6 | Related sound (e.g., similar place) |
| 0.5 - 1.0 | 0.8 | Unrelated sound |
| 1.0 | 1.0 | Completely wrong |

For deletions and insertions, severity = 1.0 (full penalty).

## Input

From `real_and_transcribed_words_ipa` (already computed in pipeline):

```python
[
    (["TH", "R", "IH1"], ["T", "R", "IH1"]),   # word 0: TH→T substitution
    (["HH", "EH1", "L"], ["HH", "EH1", "L"]),   # word 1: correct
    ...
]
```

## Output

```python
[
    WordErrors(word="three", score=67.0, errors=[
        DetectedError(error_type="substitution", expected="TH", actual="T", position=0, severity=1.0)
    ], is_correct=False),
    WordErrors(word="hello", score=100.0, errors=[], is_correct=True),
    ...
]
```

## Exit Criteria

* Substitutions, deletions, and insertions correctly identified
* Error position in phoneme sequence available
* Severity assigned based on phoneme cost
* All existing tests still pass
* New tests validate error detection on known phoneme pairs
