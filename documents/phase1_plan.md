
Phase 1 Plan: Replace Whisper-base with Faster-Whisper
Objective
Replace the HuggingFace transformers Whisper-base pipeline with faster-whisper (CTranslate2-based) for faster transcription and better quality, while maintaining the existing IASRModel interface so the rest of the system works unchanged.
Current State
ASR file: whisper_wrapper.py — uses transformers.pipeline("automatic-speech-recognition", model="openai/whisper-base")
Interface: ModelInterfaces.IASRModel requires processAudio(audio), getTranscript() -> str, getWordLocations() -> list
Model factory: models.py:getASRModel() — returns WhisperASRModel() when use_whisper=True
Instantiation: lambdaSpeechToScore.py creates two trainers at module load (one per language), each loading a Whisper model
Audio format: arrives as torch.Tensor shape [1, num_samples], ASR receives audio[0] as numpy
What to Create
1. speech/__init__.py (empty file)
Create the speech/ package directory.
2. speech/faster_whisper_wrapper.py
A new class FasterWhisperASRModel implementing IASRModel.
Constructor __init__(self, model_size="large-v3-turbo", device="cuda", compute_type="float16"):
Import from faster_whisper import WhisperModel
Store model config parameters
Lazily initialize self.model = None (load on first processAudio call to avoid loading both language models' ASR at startup if only one is used)
Initialize self._transcript = "", self._word_locations = [], self.sample_rate = 16000
Method processAudio(self, audio):
Accept audio as torch.Tensor or np.ndarray (same as existing)
Convert to 1D float32 numpy array: if tensor, do audio.detach().cpu().numpy(); if 2D, take audio[0]; ensure .astype(np.float32)
Lazy-load model on first call: self.model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
Call segments, info = self.model.transcribe(audio_np, beam_size=5, word_timestamps=True)
Iterate over segments, collect full text from segment.text
For each segment, iterate segment.words to get word-level data:
word.word — the text
word.start — start time in seconds (float)
word.end — end time in seconds (float)
word.probability — confidence score (float, 0-1)
Build self._word_locations as list of dicts matching existing format:
{"word": word.word.strip(),
 "start_ts": word.start * self.sample_rate,
 "end_ts": word.end * self.sample_rate,
 "tag": "processed"}
Build self._transcript as concatenated word texts (space-joined)
Method getTranscript(self) -> str:
Return self._transcript
Method getWordLocations(self) -> list:
Return self._word_locations
Key compatibility notes:
The output format MUST exactly match WhisperASRModel output so downstream code (pronunciationTrainer.getTranscriptAndWordsLocations()) works unchanged
start_ts and end_ts must be in sample positions (seconds × 16000), same as current
word.word from faster-whisper may include leading spaces — strip them
Handle empty segments gracefully (empty transcript, empty word list)
3. Update models.py
Modify getASRModel() function:
Change the use_whisper=True branch to import and return FasterWhisperASRModel instead of WhisperASRModel
Keep WhisperASRModel import as fallback (optional, or remove)
The function currently ignores the language parameter for Whisper — keep this behavior
def getASRModel(language: str, use_whisper: bool = True) -> IASRModel:
    if use_whisper:
        from speech.faster_whisper_wrapper import FasterWhisperASRModel
        return FasterWhisperASRModel()
    # ... rest unchanged (Silero fallback)
4. Update requirements.txt
Add faster-whisper to requirements. The existing transformers dependency can remain (used by translation model and potentially other things).
5. Update lambdaSpeechToScore.py
No changes needed to this file — it calls pronunciationTrainer.getTrainer() which calls models.getASRModel(). The change in models.py flows through automatically.
What NOT to Change
ModelInterfaces.py — the IASRModel interface stays the same
pronunciationTrainer.py — consumes the interface, no changes needed
lambdaSpeechToScore.py — no changes needed
WordMatching.py, WordMetrics.py — no changes needed
webApp.py — no changes needed
Frontend files — no changes needed
Model Configuration
Model: large-v3-turbo (best speed/quality tradeoff for RTX 3060)
Device: cuda
Compute type: float16 (half precision for speed on RTX 3060)
Beam size: 5 (default, good quality)
Word timestamps: True (required for word-level alignment)
File Changes Summary
File	Action
speech/__init__.py	CREATE
speech/faster_whisper_wrapper.py	CREATE
models.py	MODIFY
requirements.txt	MODIFY
Testing / Verification
Run python -c "from speech.faster_whisper_wrapper import FasterWhisperASRModel; print('Import OK')" to verify import
Run python webApp.py — server should start without errors, models should load
Test via browser: record audio, verify /GetAccuracyFromRecordedAudio returns valid JSON with all expected fields
Run existing unit tests: python -m pytest unitTests.py (note: existing tests load the trainer at module level, so this exercises the new ASR)
Compare speed: time the ASR step before and after the change
Exit Criteria
FasterWhisperASRModel implements IASRModel interface correctly
/GetAccuracyFromRecordedAudio endpoint returns identical JSON structure
Word timestamps are in correct sample positions (seconds × 16000)
Model loads and runs on CUDA (RTX 3060)
Faster than previous Whisper-base pipeline
All existing unit tests pass