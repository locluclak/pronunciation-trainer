# Phase 9: Feedback Generator

## Objective

Generate actionable pronunciation advice for each detected error. Map phoneme errors to human-readable tips explaining how to produce the correct sound.

## Motivation

Error detection (Phase 8) tells users *what* went wrong. Feedback generation tells them *how to fix it*. For example, "Your TH sounded closer to T. Place your tongue lightly between your teeth."

## Create

```text
feedback/
├── feedback_generator.py
└── pronunciation_tips.json
```

## pronunciation_tips.json

Static JSON file mapping phoneme pairs to pronunciation tips. Structure:

```json
{
  "tips": {
    "TH→T": "Place your tongue gently between your teeth and blow air. The T sound stops at the teeth, while TH continues through.",
    "TH→D": "Touch your tongue tip to between your teeth. Vibrate your vocal cords while blowing air through.",
    "TH→S": "Place your tongue between your teeth, not behind them. Blow air gently without a hissing sound.",
    "TH→F": "Place your tongue between your teeth, not your lip. Blow air through the gap.",
    "R→L": "Curl your tongue tip backward without touching the roof of your mouth. L touches the ridge, R does not.",
    "V→B": "Touch your lower lip to your upper teeth and vibrate. Do not close your lips completely.",
    "W→V": "Round your lips for W. For V, touch lower lip to upper teeth.",
    "IY→IH": "For IY (ee), stretch your lips wide. For IH (ih), relax slightly.",
    "EH→AE": "For EH (eh), open mouth moderately. For AE (ah), drop your jaw lower.",
    "OW→O": "For OW, start with lips rounded and glide. For O, keep lips static.",
    "default_sub": "Listen carefully to the native pronunciation and try to match the sound.",
    "default_del": "This sound was missing. Pay attention to this part of the word.",
    "default_ins": "An extra sound was added. Try to speak more precisely."
  }
}
```

## Design

### FeedbackGenerator class

```python
class FeedbackGenerator:
    """Generates human-readable pronunciation feedback from detected errors."""
    
    def __init__(self, tips_path=None):
        # Load pronunciation_tips.json
        # Build lookup: (expected, actual) -> tip
    
    def generate_word_feedback(self, word_errors: WordErrors) -> dict:
        """
        Generate feedback for a single word.
        
        Returns:
            {
                "word": str,
                "score": float,
                "errors": [...],
                "feedback": str   # human-readable feedback message
            }
        """
    
    def generate_feedback(self, all_word_errors: List[WordErrors]) -> List[dict]:
        """
        Generate feedback for all words.
        Returns list of per-word feedback dicts.
        """
```

### Feedback text generation rules

1. **Single error**: Direct message
   ```
   "Your TH sounded closer to T. Place your tongue gently between your teeth."
   ```

2. **Multiple errors**: Prioritize by severity, combine messages
   ```
   "Two issues found: Your TH sounded closer to T (place your tongue between your teeth), and R was missing (curl your tongue backward)."
   ```

3. **No errors**: Positive reinforcement
   ```
   "Great pronunciation!"
   ```

4. **Word not found** (mapped to '-'):
   ```
   "This word was not detected in your speech."
   ```

### Priority ordering

Errors sorted by severity (highest first), then by position (earliest first). This ensures the most impactful errors are mentioned first.

### Tip lookup

1. Try exact pair: `f"{expected}→{actual}"` (e.g., `"TH→T"`)
2. Try expected-only: `expected` (e.g., `"TH"`)
3. Fall back to category default: `"default_sub"`, `"default_del"`, or `"default_ins"`

## Modify

### pronunciationTrainer.py

After computing errors, generate feedback:

```python
result['word_feedback'] = feedback_generator.generate_feedback(word_errors)
```

### lambdaSpeechToScore.py

Add `feedback` field to API response (list of per-word feedback strings).

## Exit Criteria

* Every detected error maps to a feedback message
* Feedback is concise (1-2 sentences) and actionable
* Unknown phoneme pairs fall back to generic tips
* All existing tests still pass
* New tests validate feedback generation for known error patterns
