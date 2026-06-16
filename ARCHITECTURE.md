# AI Pronunciation Trainer - Architecture

Note: Use conda enviroment to run this project. If you are AI, you should run code with conda enviroment name `pronunciation`

## Overview
The AI Pronunciation Trainer is a web application that helps users improve their pronunciation by providing AI-powered feedback on their spoken language. The system analyzes user recordings, compares them with reference text, and provides detailed accuracy scores.

## System Architecture

### Frontend (Web Interface)
- **Technology**: HTML5, CSS3, JavaScript (ES6+), Bootstrap 5
- **Components**:
  - **Main HTML Template** (`templates/main.html`): Responsive web interface with language selection, recording controls, and result display
  - **JavaScript Callbacks** (`static/javascript/callbacks.js`): Handles user interactions, API calls, audio recording/playback, and UI state management
  - **Audio Processing**: Uses Web Audio API and MediaRecorder for browser-based audio capture
  - **Speech Synthesis**: Uses Web Speech API for text-to-speech playback

### Backend (Python Flask Server)
- **Technology**: Python 3.x, Flask framework
- **Entry Point**: `webApp.py` - Main Flask application with REST API endpoints
- **API Endpoints**:
  - `POST /getAudioFromText`: Generates audio from text using TTS
  - `POST /getSample`: Retrieves random pronunciation samples from database
  - `POST /GetAccuracyFromRecordedAudio`: Processes recorded audio and returns pronunciation scores

### Core Modules

#### 1. Text-to-Speech (TTS)
- **File**: `lambdaTTS.py`
- **Technology**: Silero TTS models (torch hub)
- **Function**: Converts text to audio for playback
- **Languages Supported**: German (de), English (en)

#### 2. Speech-to-Score (STS)
- **File**: `lambdaSpeechToScore.py`
- **Technology**: Whisper ASR + custom pronunciation scoring
- **Function**: Analyzes recorded audio against reference text
- **Pipeline**:
  1. Audio preprocessing (resampling to 16kHz)
  2. Speech recognition using Whisper
  3. Word alignment and matching
  4. IPA phoneme conversion
  5. Pronunciation accuracy calculation

#### 3. Sample Management
- **File**: `lambdaGetSample.py`
- **Function**: Manages pronunciation sample database
- **Features**:
  - Category-based sampling (Random, Easy, Medium, Hard)
  - Language-specific databases
  - IPA transcription generation

#### 4. AI Models
- **File**: `models.py`
- **Function**: Model factory for different AI components
- **Components**:
  - **ASR Models**: Whisper (primary), Silero STT (fallback)
  - **TTS Models**: Silero TTS
  - **Translation Models**: Helsinki-NLP opus-mt

#### 5. Model Interfaces
- **File**: `ModelInterfaces.py`
- **Function**: Abstract base classes for AI models
- **Interfaces**:
  - `IASRModel`: Automatic Speech Recognition
  - `ITextToSpeechModel`: Text-to-Speech
  - `ITextToPhonemModel`: Text-to-IPA conversion
  - `ITranslationModel`: Machine translation

#### 6. AI Model Implementations
- **File**: `AIModels.py`
- **Function**: Concrete implementations of model interfaces
- **Classes**:
  - `NeuralASR`: Wraps PyTorch ASR models
  - `NeuralTTS`: Wraps PyTorch TTS models
  - `NeuralTranslator`: Wraps Hugging Face translation models

#### 7. Rule-Based Models
- **File**: `RuleBasedModels.py`
- **Function**: Phoneme conversion using rule-based approaches
- **Implementations**:
  - `EpitranPhonemConverter`: German IPA conversion using Epitran
  - `EngPhonemConverter`: English IPA conversion using eng_to_ipa

#### 8. Pronunciation Trainer
- **File**: `pronunciationTrainer.py`
- **Function**: Core scoring engine
- **Pipeline**:
  1. Audio preprocessing and normalization
  2. Speech-to-text transcription
  3. Word-level alignment
  4. IPA phoneme comparison
  5. Edit distance calculation
  6. Accuracy scoring and categorization

#### 9. Whisper Wrapper
- **File**: `whisper_wrapper.py`
- **Function**: Wraps Hugging Face Whisper pipeline
- **Features**:
  - Word-level timestamps
  - Configurable model size
  - Automatic resampling

### Data Flow

```
User Browser
    ↓
[Recording] → [Base64 Audio] → POST /GetAccuracyFromRecordedAudio
    ↓
[Audio Preprocessing] → Resample to 16kHz
    ↓
[ASR Model] → Whisper transcription + word timestamps
    ↓
[Word Matching] → Align spoken words with reference text
    ↓
[IPA Conversion] → Convert both texts to IPA phonemes
    ↓
[Accuracy Calculation] → Edit distance on IPA sequences
    ↓
[Score Response] → JSON with accuracy, IPA, timestamps, categories
    ↓
[UI Update] → Color-coded text, playback controls, score display
```

### Database Structure
- **Location**: `./databases/` directory
- **Format**: CSV files with semicolon delimiter
- **Naming**: `data_{language}.csv` (e.g., `data_de.csv`, `data_en.csv`)
- **Columns**: `sentence` (text to practice)

### Configuration
- **Sampling Rate**: 16kHz (resampled from 48kHz input)
- **Audio Format**: OGG (browser recording) → WAV (processing)
- **Categories**: Based on word count (0-8: Easy, 8-20: Medium, 20+: Hard)
- **Scoring Thresholds**: 
  - Good: ≥70%
  - Medium: 30-69%
  - Poor: <30%

### Dependencies
- **Core**: PyTorch, Transformers, Flask, Pandas
- **Audio**: torchaudio, soundfile, audioread, ffmpeg
- **NLP**: Epitran, eng_to_ipa, Helsinki-NLP translation models
- **Utilities**: NumPy, base64, tempfile

### Deployment
- **Local**: `python webApp.py` (runs on port 3000)
- **Production**: AWS Lambda + API Gateway (referenced in comments)
- **Frontend**: Static files served by Flask

### Language Support
Currently supported languages:
1. **German (de)**: Full support with Epitran IPA conversion
2. **English (en)**: Full support with eng_to_ipa conversion

Adding new languages requires:
1. Database CSV file
2. IPA conversion rules
3. ASR model support
4. Frontend language options

## Key Design Patterns

### 1. Interface-Based Design
All AI models implement abstract interfaces, allowing easy swapping of implementations (e.g., Whisper vs Silero ASR).

### 2. Lambda Architecture
Backend functions follow AWS Lambda handler pattern for potential serverless deployment.

### 3. Stateless Processing
Each API request is processed independently without server-side session state.

### 4. Frontend-Heavy Logic
Most UI state management and audio handling happens in the browser.

### 5. Model Caching
Models are loaded once at startup and reused across requests.

## Performance Considerations

### Cold Start Mitigation
- Server initialization endpoint for Lambda warm-up
- Model preloading at startup
- Audio file caching in browser

### Optimization Areas
1. **Model Loading**: Lazy loading of language-specific models
2. **Audio Processing**: Efficient resampling and normalization
3. **IPA Conversion**: Caching of common word conversions
4. **Frontend**: Web Workers for heavy computations (potential)

## Security Notes

### Current Implementation
- CORS enabled for all origins
- Public API key in frontend code
- No authentication system

### Recommendations for Production
1. Implement proper API key management
2. Add rate limiting
3. Input validation and sanitization
4. HTTPS enforcement
5. Content Security Policy headers

## Future Enhancements

### Short-term
1. Additional language support (Spanish, French, etc.)
2. User progress tracking
3. Pronunciation history and analytics
4. Mobile-responsive improvements

### Medium-term
1. User authentication system
2. Custom text input for practice
3. Real-time pronunciation feedback
4. Gamification elements (badges, streaks)

### Long-term
1. Mobile applications (React Native/Flutter)
2. Advanced analytics dashboard
3. Multi-user classroom features
4. Integration with language learning platforms

## Conclusion

The AI Pronunciation Trainer demonstrates a clean separation between frontend presentation and backend processing. The modular architecture allows for easy extension of language support and AI model upgrades. The system effectively combines modern AI models with web technologies to create an accessible language learning tool.