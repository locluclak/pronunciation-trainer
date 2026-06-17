<p align="center">
  <img src="images/logo.png" alt="Logo" width="100">
</p>

<h1 align="center">AI Pronunciation Trainer</h1>

<p align="center">
  AI-powered pronunciation practice with real-time feedback, IPA transcription, and detailed scoring.
</p>

<p align="center">
  <a href="#features">Features</a> |
  <a href="#demo">Demo</a> |
  <a href="#setup">Setup</a> |
  <a href="#usage">Usage</a> |
  <a href="#acknowledgments">Acknowledgments</a>
</p>

---

## Features

### Sentence Practice
Practice full sentences with AI-powered pronunciation scoring. Record yourself, compare with native pronunciation, and get detailed feedback on each word.

![Sentence Practice](images/score_sentence_withanalyze.png)

- **IPA Transcription** — See the phonetic breakdown of every sentence
- **Word Breakdown** — Color-coded chips show which words you pronounced correctly (green) and which need improvement (red)
- **Prosody Analysis** — Speech rate, pauses, pitch, and rhythm scored individually
- **Custom Text** — Type any sentence you want to practice

### Word Practice
Focus on individual words that are difficult for you. Type any word or pick from curated practice sets.

![Word Practice](images/score_single_word.png)

- **Instant IPA** — Look up the IPA transcription for any English word
- **Targeted Feedback** — See exactly which sounds you need to work on
- **Error Analysis** — Detailed explanation of pronunciation mistakes with tips

### Curated Practice Sets
Struggling with specific sounds? Choose from built-in word lists organized by common pronunciation challenges.

![Practice Sets](images/practice_word_sets.png)

- **TH Sounds** — Master θ and ð (think, this, that, three...)
- **R vs L** — Distinguish English R from L
- **V vs W** — Tell apart voiced labiodental V from bilabial W
- **Short vs Long Vowels** — Distinguish tense and lax vowel pairs
- **Consonant Clusters** — Practice complex consonant combinations
- **Silent Letters** — Words with silent consonants

### Progress Tracking
Monitor your improvement over time with session history and score trends.

![History & Score Trend](images/history_score_trend.png)

- **Total Sessions** — Track how much you've practiced
- **Average & Best Score** — See your overall performance
- **Score Trend Chart** — Visualize your progress over time
- **Streak** — Stay motivated with practice streaks

### Multi-Language Support
- English (with Piper TTS natural voice)
- German (with Piper TTS natural voice)

---

## Setup

### Option 1: Docker (Recommended)

```bash
docker compose up --build
```

Then open http://localhost:3000 in your browser.

### Option 2: Local Installation

#### Prerequisites
- Python 3.10+
- ffmpeg ([download here](https://ffmpeg.org/download.html))

#### Install

```bash
# Clone the repository
git clone https://github.com/locluclak/ai-pronunciation-trainer.git
cd ai-pronunciation-trainer

# Install dependencies
pip install -r requirements.txt

# Run the app
python webApp.py
```

The app will open automatically at http://127.0.0.1:3000.

#### ffmpeg Setup (Windows)

Add ffmpeg's `bin` folder to your system PATH:
1. Download ffmpeg from https://ffmpeg.org/download.html
2. Extract and locate the `bin` folder
3. Add to PATH: Settings → System → About → Advanced system settings → Environment Variables → Path → Edit → New → paste the bin folder path

#### ffmpeg Setup (macOS)

```bash
brew install ffmpeg
```

---

## Usage

### Sentence Practice
1. Click **New Sentence** to get a random sentence, or type your own in **Custom Text**
2. Click **Listen** to hear the native pronunciation
3. Click the ** microphone** button to record yourself
4. Click the **microphone** button again to stop recording
5. View your score, word breakdown, and prosody analysis

### Word Practice
1. Switch to the **Word** tab
2. Type any word and click **IPA** to see its phonetic transcription
3. Pick a word from the **Practice Sets** or type your own
4. Record yourself and get detailed feedback on your pronunciation

### Progress History
1. Switch to the **History** tab
2. View your total sessions, average score, best score, and streak
3. Track your improvement with the **Score Trend** chart

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Vanilla HTML/CSS/JS |
| Backend | Python Flask |
| ASR | Faster-Whisper / WhisperX |
| TTS | Piper TTS (ONNX) |
| IPA | CMUdict + g2p-en / Epitran |
| Prosody | Praat-parselmouth |

---

## Acknowledgments

This project is built upon the excellent work of [Thiago Lobato](https://github.com/Thiagohgl) and his original [AI Pronunciation Trainer](https://github.com/Thiagohgl/ai-pronunciation-trainer). The original project provided the foundation for pronunciation scoring, phoneme analysis, and the core architecture that made this enhanced version possible.

A big thank you to:
- **Thiago Lobato** — for creating the original project and making it open source
- **Piper TTS** — for the lightweight, natural-sounding text-to-speech engine
- **WhisperX** — for accurate word-level alignment
- **Faster-Whisper** — for efficient speech recognition

---

<p align="center">
  Made with care by <a href="https://github.com/locluclak">locluclak</a>
</p>
