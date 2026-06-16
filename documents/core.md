# Core Pronunciation Scoring Model

This document describes how the AI Pronunciation Trainer evaluates spoken English pronunciation. The system compares what the user **said** (via ASR) against what they **should have said** (the expected text), using IPA phoneme representation and edit-distance scoring.

---

## Pipeline Overview

```
User records audio (WebM/OGG)
        |
        v
[1] Audio Preprocessing          (pronunciationTrainer.py)
  - Resample to 16kHz
  - Remove DC offset, normalize amplitude
        |
        v
[2] ASR Transcription            (whisper_wrapper.py)
  - Whisper-base model transcribes audio -> text
  - Extracts word-level timestamps
        |
        v
[3] IPA Phoneme Conversion       (RuleBasedModels.py)
  - Convert expected text -> IPA string
  - Convert transcribed text -> IPA string
        |
        v
[4] Word Alignment               (WordMatching.py)
  - DTW aligns transcribed words to expected words
  - Uses edit-distance cost matrix
        |
        v
[5] Pronunciation Scoring        (pronunciationTrainer.py)
  - Levenshtein edit distance on IPA strings
  - Per-word accuracy + overall accuracy
        |
        v
[6] Letter-Level Feedback        (lambdaSpeechToScore.py)
  - Character-by-character correctness per word
        |
        v
JSON response with scores, IPA, timestamps, categories
```

---

## Stage 1: Audio Preprocessing

**File:** `pronunciationTrainer.py:193-196`

The raw audio from the browser is resampled to 16kHz (from 48kHz) using `torchaudio.transforms.Resample`, then normalized:

```python
def preprocessAudio(self, audio):
    audio = audio - torch.mean(audio)    # Remove DC offset
    audio = audio / torch.max(torch.abs(audio))  # Normalize to [-1, 1]
    return audio
```

This ensures consistent audio levels regardless of the user's microphone.

---

## Stage 2: ASR Transcription (Whisper)

**File:** `whisper_wrapper.py`

**Model:** `openai/whisper-base` via HuggingFace `transformers.pipeline`

The Whisper model performs two functions:

1. **Transcription** - Converts spoken audio to text
2. **Word Timestamps** - Returns start/end sample positions for each word

```python
result = self.asr(audio[0])  # Returns { "text": "...", "chunks": [...] }
```

Each chunk contains a word and its timestamp boundaries (converted to sample positions at 16kHz). A 5% fade margin (800 samples) is added around each word boundary to account for timing imprecision.

**Key output:**
- `recording_transcript`: The full text Whisper heard
- `word_locations`: List of `(start_sample, end_sample)` pairs per word

---

## Stage 3: IPA Phoneme Conversion

**File:** `RuleBasedModels.py:32-40`

For English, the system uses the `eng_to_ipa` library to convert text to IPA (International Phonetic Alphabet) phoneme strings.

```python
class EngPhonemConverter:
    def convertToPhonem(self, sentence: str) -> str:
        phonem_representation = eng_to_ipa.convert(sentence)
        phonem_representation = phonem_representation.replace('*', '')  # Remove stress markers
        return phonem_representation
```

**Examples:**
| Word | IPA Output |
|---|---|
| "hello" | `hello` |
| "world" | `wrld` |
| "the" | `TH` |

The `*` characters (stress markers from `eng_to_ipa`) are stripped so they don't affect edit-distance comparison.

**Both** the expected sentence and the ASR transcription are converted to IPA. The scoring then operates on IPA strings, not raw text, so pronunciation differences are captured phonetically.

---

## Stage 4: Word Alignment (DTW)

**File:** `WordMatching.py`

Since the user may speak more or fewer words than expected (or Whisper may hallucinate/miss words), the system needs to **align** the transcribed words to the expected words.

### Step 1: Cost Matrix Construction

A pairwise edit-distance matrix is built between all transcribed words and all expected words:

```python
word_distance_matrix[i][j] = edit_distance_python(words_estimated[i], words_real[j])
```

A "blank" row is added (offset_blank = 1) to handle missing words. The blank row cost for each expected word equals the word's length (maximum penalty = completely missed).

### Step 2: DTW Alignment

The system uses **Dynamic Time Warping** (`dtwalign.dtw_from_distance_matrix`) to find the optimal alignment path through the cost matrix. This is equivalent to finding the sequence of word-to-word mappings that minimizes total edit distance.

The DTW path is transposed (`.T`) because the distance matrix is oriented as `[estimated x real]` while DTW expects `[real x estimated]`.

### Step 3: Result Extraction

From the DTW warping path, each expected word is mapped to its best-matching transcribed word. If no transcribed word maps to an expected word, it's marked as `-` (not found).

**Key output:**
- `mapped_words`: The transcribed word aligned to each expected word
- `mapped_words_indices`: The index in the transcription for each expected word

---

## Stage 5: Pronunciation Scoring

**File:** `pronunciationTrainer.py:157-176`

### Per-Word Accuracy

For each expected word and its aligned transcribed word, both are converted to IPA. Then Levenshtein edit distance is computed on the IPA strings:

```
per_word_accuracy = (len(expected_ipa) - edit_distance(expected_ipa, transcribed_ipa))
                    / len(expected_ipa) * 100
```

### Overall Accuracy

Aggregated across all words:

```
overall_accuracy = (total_phonemes - total_mismatches) / total_phonemes * 100
```

Where `total_phonemes` is the sum of IPA string lengths for all expected words, and `total_mismatches` is the sum of all edit distances.

### Edit Distance Algorithm

**File:** `WordMetrics.py:31-55`

Standard Levenshtein distance using dynamic programming:

```python
def edit_distance_python(seq1, seq2):
    matrix[x,y] = min(
        matrix[x-1, y] + 1,      # Deletion
        matrix[x-1, y-1] + cost,  # Substitution (cost = 0 if match, 1 if mismatch)
        matrix[x, y-1] + 1        # Insertion
    )
```

---

## Stage 6: Letter-Level Feedback

**File:** `lambdaSpeechToScore.py:79-88`, `WordMatching.py:173-182`

For visual feedback (coloring individual letters in the UI), the system performs a second pass at the character level:

1. For each expected word and its aligned transcribed word, run DTW again at the **character level**
2. Compare each character position: correct if characters match or if the expected character is punctuation

```python
def getWhichLettersWereTranscribedCorrectly(real_word, transcribed_word):
    is_letter_correct = []
    for idx, letter in enumerate(real_word):
        if letter == transcribed_word[idx] or letter in punctuation:
            is_letter_correct.append(1)  # Correct
        else:
            is_letter_correct.append(0)  # Incorrect
    return is_letter_correct
```

This produces a binary correctness mask per word, returned as `is_letter_correct_all_words` in the response.

---

## Category System

**File:** `pronunciationTrainer.py:42, 181-191`

Each word is assigned a pronunciation category based on its accuracy score:

```python
categories_thresholds = np.array([80, 60, 59])

def getPronunciationCategoryFromAccuracy(self, accuracy):
    return np.argmin(abs(self.categories_thresholds - accuracy))
```

This maps accuracy to the nearest threshold index:

| Category | Threshold | Label | Typical Use |
|---|---|---|---|
| 0 | 80 | Good | Green color in UI |
| 1 | 60 | Okay | Yellow/orange color |
| 2 | 59 | Bad | Red color in UI |

**Note:** The `argmin(abs(...))` approach means:
- Accuracy >= 70 -> Category 0 (closer to 80 than 60)
- Accuracy 59.5-70 -> Category 1 (closer to 60)
- Accuracy < 59.5 -> Category 2 (closer to 59)

---

## Complete Response Structure

The final JSON response returned to the frontend:

```json
{
  "recording_transcript": "what Whisper heard",
  "ipa_transcript": "IPA of what Whisper heard",
  "pronunciation_accuracy": "85",
  "real_transcripts": "expected word1 expected word2 ...",
  "matched_transcripts": "transcribed_word1 transcribed_word2 ...",
  "real_transcripts_ipa": "IPA of expected words",
  "matched_transcripts_ipa": "IPA of transcribed words",
  "pair_accuracy_category": "0 1 0 2 ...",
  "start_time": "0.1 0.5 1.2 ...",
  "end_time": "0.4 0.9 1.6 ...",
  "is_letter_correct_all_words": "11010 011 1110 ..."
}
```

---

## Key Limitations & Enhancement Opportunities

1. **IPA conversion quality**: `eng_to_ipa` is rule-based and doesn't handle all English irregularities. Some words may get incorrect IPA. Consider using a grapheme-to-phoneme (G2P) model like `g2p_en` or a pronunciation dictionary (CMU Pronouncing Dictionary).

2. **Scoring operates on IPA strings, not phoneme sequences**: The edit distance treats IPA as a character string, not as a sequence of discrete phoneme tokens. Multi-character IPA symbols (e.g., `sh`, `th`, `ch`) could be split incorrectly. Tokenizing into proper phoneme units would improve accuracy.

3. **No stress/tone evaluation**: Stress markers (`*`) are stripped. The system doesn't evaluate whether the user stressed the correct syllables.

4. **No rhythm/prosody evaluation**: The system only checks *what* was said, not *how* it was said (timing, intonation). Word timestamps are collected but not used for scoring.

5. **Whisper errors propagate**: If Whisper mishears a correctly pronounced word, the user is penalized. There's no confidence weighting or fallback mechanism.

6. **Category thresholds are static**: The `[80, 60, 59]` thresholds are hardcoded and not per-word or per-difficulty. A common word mispronounced should be penalized differently than a rare word.

7. **Letter-level feedback uses character alignment, not phoneme alignment**: The letter correctness check compares raw characters, which doesn't account for phonetic relationships (e.g., "c" and "k" produce the same sound in many contexts).
