# Phase 7: Prosody Analysis

## Objective

Evaluate speaking quality beyond pronunciation accuracy. Add speech rate, rhythm, pitch variation, and pause analysis to the scoring pipeline.

## Motivation

Current scoring only measures *what* was said (phoneme accuracy). Prosody analysis measures *how* it was said:

- **Speech rate**: Too fast = mumbled, too slow = hesitant
- **Rhythm**: English is stress-timed, not syllable-timed
- **Pitch variation**: Monotone = flat, excessive variation = unnatural
- **Pauses**: Unfilled pauses indicate hesitation or word-finding difficulty

## New Dependency

```bash
pip install praat-parselmouth
```

This is a Python wrapper around Praat, the standard tool for phonetic analysis. It provides:

- Pitch (F0) extraction
- Intensity (energy) extraction
- Voice activity detection
- Duration measurements

Note: parselmouth requires a C++ Praat binary. On Windows, it's bundled. On Linux/macOS, may need `praat` installed separately.

## Create

```text
prosody/
├── __init__.py
└── prosody_analyzer.py
```

## Design

### ProsodyAnalyzer class

```python
class ProsodyAnalyzer:
    """Analyzes prosodic features of speech: rate, rhythm, pitch, pauses."""
    
    def __init__(self, sample_rate=16000):
        self.sample_rate = sample_rate
    
    def analyze(self, audio, word_boundaries=None):
        """
        Args:
            audio: torch.Tensor, shape [samples], 16kHz
            word_boundaries: list of {start, end, word} dicts from alignment
        
        Returns:
            ProsodyResult with all prosodic metrics
        """
```

### ProsodyResult dataclass

```python
@dataclass
class ProsodyResult:
    # Speech rate
    speech_rate: float          # syllables per second (ideal: 4-6 for English)
    speech_rate_score: float    # 0-100, based on distance from ideal range
    
    # Pause analysis
    pause_count: int            # number of unfilled pauses
    pause_ratio: float          # total pause duration / total duration
    pause_score: float          # 0-100, penalizes excessive pausing
    
    # Pitch (F0) analysis
    pitch_mean: float           # mean F0 in Hz
    pitch_std: float            # F0 standard deviation (variation)
    pitch_range: float          # max F0 - min F0
    pitch_score: float          # 0-100, rewards natural variation
    
    # Rhythm analysis
    rhythm_regularity: float    # coefficient of variation of inter-stress intervals
    rhythm_score: float         # 0-100, rewards consistent stress timing
    
    # Overall prosody score
    prosody_score: float        # weighted average of component scores
```

## Metrics Detail

### 1. Speech Rate

```python
def _compute_speech_rate(self, audio, word_boundaries):
    # Count syllables (approximate: use vowel nuclei from phonemes or word-level estimates)
    # Divide by total speaking duration (excluding pauses)
    # Ideal range: 4-6 syllables/second for English
    # Score: 100 if in range, linear decay outside range
```

### 2. Pause Analysis

```python
def _compute_pauses(self, audio):
    # Use parselmouth VoiceActivityDetection or energy threshold
    # Detect silence segments > 200ms as pauses
    # Return pause count, total duration, ratio
    # Score: 100 if pause_ratio < 0.15, linear decay above
```

### 3. Pitch Variation

```python
def _compute_pitch(self, audio):
    # Use parselmouth Sound.to_pitch() for F0 extraction
    # Compute mean, std, range of voiced F0 values
    # Score: 100 if std is in natural range (15-40 Hz for English)
    # Penalize both monotone (too low std) and erratic (too high std)
```

### 4. Rhythm (Stress Timing)

```python
def _compute_rhythm(self, word_boundaries):
    # English is stress-timed: stressed syllables occur at roughly regular intervals
    # Measure inter-stress interval regularity
    # If word_boundaries available, use word durations to estimate stress pattern
    # Score: 100 if CV of inter-stress intervals < 0.3
```

## Modify

### pronunciationTrainer.py

- Add `ProsodyAnalyzer` to `__init__`
- `processAudioForGivenText()` calls prosody analyzer after scoring
- Return prosody metrics in result dict

### lambdaSpeechToScore.py

Add to response:

```json
{
  "prosody": {
    "speech_rate": 5.2,
    "speech_rate_score": 85,
    "pause_count": 3,
    "pause_ratio": 0.12,
    "pause_score": 90,
    "pitch_mean": 145.3,
    "pitch_std": 28.5,
    "pitch_score": 78,
    "rhythm_score": 72,
    "prosody_score": 81
  }
}
```

## Scoring Weights

Default weights for overall prosody score:

```python
PROSODY_WEIGHTS = {
    "speech_rate": 0.30,
    "pause": 0.20,
    "pitch": 0.25,
    "rhythm": 0.25,
}
```

## Exit Criteria

* Speech rate measured in syllables/second
* Pause detection identifies unfilled pauses > 200ms
* Pitch variation computed from F0 contour
* Rhythm regularity estimated from word timing
* All prosody metrics returned in API response
* Existing tests still pass
* New tests validate prosody metric ranges and score computation
