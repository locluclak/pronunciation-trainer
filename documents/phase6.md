# Phase 6: WhisperX Forced Alignment

## Objective

Replace text-only DTW word alignment with WhisperX forced alignment to get accurate character-level and phoneme-level timestamps. This enables precise timing analysis for prosody scoring.

## Motivation

Current problems with text-only DTW alignment:

1. **No timing data used for alignment** — DTW operates purely on text edit distance, ignoring word timestamps entirely
2. **Poor alignment when words are repeated or missing** — DTW can't handle insertions/deletions reliably
3. **No character-level timing** — can't measure syllable duration or speech rate per word
4. **No phoneme-level timing** — can't compare reference vs actual phoneme durations

WhisperX solves these by using Montreal Forced Aligner (MFA) with wav2vec2 features to produce character-level and word-level forced alignment with precise timestamps.

## New Dependency

```bash
pip install whisperx
```

Note: whisperx also requires `torch` and `torchaudio` (already installed). It downloads alignment models on first use.

## Create

```text
alignment/
├── __init__.py
└── whisperx_aligner.py
```

## Design

### WhisperXAligner class

```python
class WhisperXAligner:
    """Wraps WhisperX for forced alignment of audio against a reference transcript."""
    
    def __init__(self, device="cuda", compute_type="float16"):
        # Load WhisperX pipeline (uses same faster-whisper backend)
        # Load alignment model (wav2vec2-based MFA)
    
    def align(self, audio, reference_text):
        """
        Args:
            audio: torch.Tensor, shape [samples], 16kHz
            reference_text: str, expected transcript
        
        Returns:
            AlignmentResult with word-level and character-level alignments
        """
```

### AlignmentResult dataclass

```python
@dataclass
class WordAlignment:
    word: str           # reference word
    start: float        # start time in seconds
    end: float          # end time in seconds
    confidence: float   # alignment confidence (0.0-1.0)
    score: float        # pronunciation score for this word
    characters: list    # list of CharAlignment

@dataclass
class CharAlignment:
    char: str           # reference character
    start: float        # start time in seconds
    end: float          # end time in seconds

@dataclass
class AlignmentResult:
    words: list[WordAlignment]   # per-word alignments
    language: str                 # detected language
```

### Key behavior

1. **Fast-path**: Run faster-whisper ASR first to get a draft transcript
2. **Forced alignment**: Use WhisperX `align()` with the reference text (not ASR output) to get precise word/character timestamps aligned to what the user *should* have said
3. **Fallback**: If alignment fails (e.g., very short audio), return empty result and let existing DTW alignment handle it
4. **German support**: WhisperX supports German alignment via `language="de"`

## Modify

### ModelInterfaces.py

Add to `IASRModel`:

```python
def getAlignmentResult(self) -> Optional[AlignmentResult]:
    """Return WhisperX alignment result if available, else None."""
```

### FasterWhisperASRModel (speech/faster_whisper_wrapper.py)

After transcription, run WhisperX forced alignment against the reference text:

```python
def processAudio(self, audio):
    # ... existing faster-whisper transcription ...
    # Then: run WhisperX forced alignment
    alignment = self._aligner.align(audio, reference_text)
    return alignment
```

### pronunciationTrainer.py

- `getAudioTranscript()` passes reference text to ASR for forced alignment
- `matchSampleAndRecordedWords()` uses WhisperX alignment results instead of DTW when available
- Word timestamps come from alignment result (more accurate than faster-whisper segments)
- Character-level timing available for prosody analysis

### lambdaSpeechToScore.py

Add to response:
- `word_boundaries`: JSON array of `{word, start, end, score}` per reference word

## Alignment Flow

```
Audio (16kHz tensor)
    │
    ├── faster-whisper → draft transcript + word locations
    │
    └── WhisperX forced alignment (against REFERENCE text, not ASR output)
        │
        ├── word-level: {word, start, end, score}
        │
        └── character-level: {char, start, end}
```

Key insight: We align the reference text to the audio, not the ASR transcript. This gives us the expected phoneme/character positions in the audio so we can measure *where* each expected sound occurred and for how long.

## Exit Criteria

* WhisperX alignment produces word-level timestamps
* Character-level timestamps available for each word
* Existing DTW alignment kept as fallback
* All existing tests still pass
* New tests validate alignment output format and timing consistency
