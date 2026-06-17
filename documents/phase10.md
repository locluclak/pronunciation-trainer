# Phase 10: API Response Upgrade

## Objective

Return a richer, restructured assessment response that includes overall scores, per-word phoneme details, error information, and feedback. Maintain backward compatibility with existing frontend fields.

## Motivation

The current API response uses flat space-separated strings. The new structure adds nested objects for richer data while keeping existing fields for backward compatibility.

## Modify

### lambdaSpeechToScore.py

Restructure the response to include both legacy fields and new structured fields.

### pronunciationTrainer.py

Thread error detection and feedback generation into the pipeline.

## New Response Schema

```json
{
  "recording_transcript": "what the user said",
  "ipa_transcript": "IPA of recording",
  "pronunciation_accuracy": "85",

  "real_transcripts": "expected word1 expected word2",
  "matched_transcripts": "spoken word1 spoken word2",
  "real_transcripts_ipa": "IPA tokens of expected",
  "matched_transcripts_ipa": "IPA tokens of spoken",
  "pair_accuracy_category": "0 1 0 2",
  "start_time": "0.1 0.5 1.2",
  "end_time": "0.4 0.9 1.6",
  "is_letter_correct_all_words": "11010 011 1110",
  "word_confidences": "0.95 0.87 0.92",

  "overall": {
    "pronunciation": 85,
    "fluency": 79,
    "prosody": 81,
    "completeness": 92
  },

  "word_scores": [
    {
      "word": "three",
      "score": 65,
      "category": 1,
      "expected_phonemes": ["TH", "R", "IH1"],
      "actual_phonemes": ["T", "R", "IH1"],
      "errors": [
        {
          "error_type": "substitution",
          "expected": "TH",
          "actual": "T",
          "position": 0,
          "severity": 1.0
        }
      ],
      "feedback": "Your TH sounded closer to T. Place your tongue gently between your teeth."
    }
  ],

  "prosody": {
    "speech_rate": 4.5,
    "speech_rate_score": 90.0,
    "pause_count": 2,
    "pause_ratio": 0.12,
    "pause_score": 85.0,
    "pitch_mean": 145.3,
    "pitch_std": 28.5,
    "pitch_range": 85.0,
    "pitch_score": 78.0,
    "rhythm_score": 72.0,
    "prosody_score": 81.0
  },

  "word_boundaries": [
    {"word": "three", "start": 0.1, "end": 0.42},
    {"word": "small", "start": 0.5, "end": 0.88}
  ]
}
```

## Overall Score Computation

```python
overall = {
    "pronunciation": pronunciation_accuracy,       # existing weighted phoneme score
    "fluency": fluency_score,                       # from prosody: speech_rate_score * 0.5 + pause_score * 0.5
    "prosody": prosody_result.prosody_score,        # existing prosody_score from ProsodyAnalyzer
    "completeness": completeness_score,             # percentage of reference words that were detected (not '-')
}
```

### Completeness

```python
detected_count = sum(1 for w in real_and_transcribed_words if w[1] != '-')
completeness = detected_count / len(real_and_transcribed_words) * 100
```

### Fluency

```python
fluency = prosody_result.speech_rate_score * 0.5 + prosody_result.pause_score * 0.5
```

## Backward Compatibility

All existing fields remain unchanged. The new fields (`overall`, `word_scores`) are additive. The frontend can adopt them incrementally.

## Modify

### pronunciationTrainer.py

Add to `processAudioForGivenText` return dict:

```python
result['word_errors'] = word_errors
result['word_feedback'] = word_feedback
result['completeness'] = completeness
result['fluency'] = fluency
```

### lambdaSpeechToScore.py

Build the new structured response alongside existing flat fields.

## Exit Criteria

* All existing fields still present in response
* New `overall` object with 4 scores
* New `word_scores` array with per-word phoneme details, errors, and feedback
* Existing frontend works without changes
* All existing tests still pass
* New tests validate response structure
