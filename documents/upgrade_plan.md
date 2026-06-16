# Pronunciation Trainer Modernization Plan

## Project Context

### Existing System

Current pipeline:

```text
Audio
→ Whisper-base
→ Transcript
→ eng_to_ipa
→ IPA String
→ Levenshtein Distance
→ Score
```

### Constraints

* Single developer project
* Laptop with RTX 3060 GPU
* No custom model training
* Local inference preferred
* Maintainable architecture
* Incremental migration
* Existing API should remain functional during migration

### Success Criteria

The upgraded system should:

* Improve pronunciation scoring accuracy
* Reduce dependence on Whisper transcription errors
* Support phoneme-level feedback
* Add fluency/prosody evaluation
* Remain fast enough for interactive use
* Run entirely on a laptop RTX 3060

---

# Target Architecture

```text
Audio
│
├── Faster-Whisper
│
├── Word Timestamps
│
├── CMUdict + G2P
│
├── Phoneme Tokens
│
├── Weighted Phoneme Scoring
│
├── Confidence Weighting
│
├── Prosody Analysis
│
├── Error Detection
│
├── Feedback Generation
│
└── Assessment Response
```

---

# Phase 1: Replace Whisper-base

## Objective

Improve transcription speed and quality.

---

## New Dependency

```bash
pip install faster-whisper
```

---

## Create

```text
speech/
└── faster_whisper_wrapper.py
```

---

## Required Interface

```python
class ASRResult:
    text: str
    segments: list
```

Method:

```python
transcribe(audio_path)
```

Returns:

```python
{
    "text": "...",
    "segments": [...]
}
```

---

## Model Selection

Default:

```python
large-v3-turbo
```

Configuration:

```yaml
asr:
  model_size: large-v3-turbo
  device: cuda
  compute_type: float16
```

---

## Exit Criteria

* Existing API still works
* Faster than Whisper-base
* Runs on RTX 3060

---

# Phase 2: Replace eng_to_ipa

## Objective

Use proper phoneme tokens.

---

## New Dependencies

```bash
pip install g2p-en
pip install nltk
```

---

## Download CMUdict

```python
import nltk
nltk.download("cmudict")
```

---

## Create

```text
phonemes/
├── normalizer.py
└── phoneme_converter.py
```

---

## Conversion Rules

Priority:

1. CMUdict lookup
2. G2P fallback

---

### Input

```python
"hello world"
```

### Output

```python
[
    ["HH", "AH", "L", "OW"],
    ["W", "ER", "L", "D"]
]
```

---

## Requirements

Never return IPA strings.

Do not use:

```python
"θɪŋk"
```

Use:

```python
["TH", "IH", "NG", "K"]
```

---

## Exit Criteria

* All words produce phoneme tokens
* Unknown words use fallback G2P
* IPA strings removed from scoring path

---

# Phase 3: Token-Based Phoneme Scoring

## Objective

Replace IPA character distance.

---

## Create

```text
scoring/
└── phoneme_distance.py
```

---

## Required Functions

```python
phoneme_edit_distance()
```

```python
word_pronunciation_score()
```

---

## Input

```python
["TH", "IH", "NG", "K"]
```

---

## Output

```python
{
    "distance": 1,
    "score": 75
}
```

---

## Requirements

Distance must operate on phoneme tokens.

Not characters.

---

## Exit Criteria

* No scoring depends on IPA strings
* Multi-character phonemes handled correctly

---

# Phase 4: Weighted Phoneme Scoring

## Objective

Make scoring linguistically meaningful.

---

## Create

```text
scoring/
├── phoneme_costs.json
└── weighted_distance.py
```

---

## Example Costs

```json
{
  "TH:T": 0.3,
  "TH:D": 0.4,
  "TH:S": 0.7,
  "TH:M": 1.0
}
```

---

## Rules

Lower penalty:

```text
TH → T
```

Higher penalty:

```text
TH → M
```

---

## Required Function

```python
weighted_phoneme_distance()
```

---

## Exit Criteria

* Similar sounds receive lower penalties
* Unrelated sounds receive higher penalties

---

# Phase 5: Confidence-Aware Scoring

## Objective

Reduce false penalties caused by ASR errors.

---

## Create

```text
scoring/
└── confidence_weighting.py
```

---

## Required Function

```python
adjust_score(
    raw_score,
    confidence
)
```

---

## Example

High confidence:

```python
confidence = 0.95
```

Use normal penalty.

Low confidence:

```python
confidence = 0.40
```

Reduce penalty impact.

---

## Exit Criteria

* Low-confidence ASR output causes less damage
* High-confidence output remains unchanged

---

# Phase 6: WhisperX Alignment

## Objective

Improve word timing and alignment.

---

## Install

```bash
pip install whisperx
```

---

## Create

```text
alignment/
└── whisperx_aligner.py
```

---

## Required Output

```json
{
  "word": "three",
  "start": 1.10,
  "end": 1.42
}
```

---

## Responsibilities

* Word timestamps
* Better alignment
* Missing word detection

---

## Do Not

Use DTW over raw word strings.

---

## Exit Criteria

* Accurate word boundaries
* Stable alignment

---

# Phase 7: Prosody Analysis

## Objective

Evaluate speaking quality.

---

## Install

```bash
pip install praat-parselmouth
```

---

## Create

```text
prosody/
└── prosody_analyzer.py
```

---

## Metrics

### Speech Rate

```python
syllables_per_second
```

### Pause Duration

```python
average_pause_length
```

### Pitch Variation

```python
pitch_variation
```

### Energy Variation

```python
energy_variation
```

---

## Output

```json
{
  "fluency": 82,
  "rhythm": 76,
  "speech_rate": 91
}
```

---

## Exit Criteria

* Prosody metrics available
* Separate from pronunciation score

---

# Phase 8: Error Detection

## Objective

Identify pronunciation mistakes.

---

## Create

```text
feedback/
└── error_detector.py
```

---

## Detect

### Substitution

```text
TH → T
```

### Deletion

```text
TH removed
```

### Insertion

```text
Extra phoneme inserted
```

---

## Output

```json
{
  "error_type": "substitution",
  "expected": "TH",
  "actual": "T"
}
```

---

## Exit Criteria

* Error type identified
* Expected vs actual phonemes available

---

# Phase 9: Feedback Generator

## Objective

Generate actionable advice.

---

## Create

```text
feedback/
├── feedback_generator.py
└── pronunciation_tips.json
```

---

## Example Tips

```json
{
  "TH": "Place the tongue gently between the teeth.",
  "R": "Curl the tongue slightly backward.",
  "V": "Touch lower lip to upper teeth and vibrate."
}
```

---

## Example Output

```json
{
  "word": "three",
  "feedback": "Your TH sounded closer to T. Place your tongue lightly between your teeth."
}
```

---

## Exit Criteria

* Every detected error maps to feedback
* Feedback is concise and actionable

---

# Phase 10: API Response Upgrade

## Objective

Return richer assessment data.

---

## New Schema

```json
{
  "recording_transcript": "...",

  "overall": {
    "pronunciation": 84,
    "fluency": 79,
    "prosody": 81,
    "completeness": 92
  },

  "word_scores": [
    {
      "word": "three",
      "score": 65,
      "expected_phonemes": ["TH", "R", "IY"],
      "actual_phonemes": ["T", "R", "IY"],
      "error_type": "substitution",
      "feedback": "Place your tongue lightly between your teeth."
    }
  ]
}
```

---

## Exit Criteria

* Frontend can display:

  * overall score
  * per-word score
  * phoneme errors
  * feedback

---

# Final File Structure

```text
speech/
├── faster_whisper_wrapper.py

phonemes/
├── normalizer.py
├── phoneme_converter.py

alignment/
├── whisperx_aligner.py

scoring/
├── phoneme_distance.py
├── weighted_distance.py
├── confidence_weighting.py
├── phoneme_costs.json

prosody/
├── prosody_analyzer.py

feedback/
├── error_detector.py
├── feedback_generator.py
├── pronunciation_tips.json

evaluation/
├── dataset/
├── run_baseline.py
├── baseline_results.json
```

---


# Explicit Non-Goals

Do NOT implement:

* Custom ASR training
* WavLM training
* HuBERT training
* Pronunciation transformer training
* Custom GOP model training
* End-to-end speech assessment models

```
```
