import numpy as np
import torch
from ModelInterfaces import IASRModel
from typing import Union


class FasterWhisperASRModel(IASRModel):

    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._model = None
        self._transcript = ""
        self._word_locations = []
        self.sample_rate = 16000

    def _load_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type
            )

    def processAudio(self, audio: Union[np.ndarray, torch.Tensor]):
        if isinstance(audio, torch.Tensor):
            audio = audio.detach().cpu().numpy()

        audio_1d = audio[0].astype(np.float32) if audio.ndim > 1 else audio.astype(np.float32)

        self._load_model()
        segments, _info = self._model.transcribe(audio_1d, beam_size=5, word_timestamps=True)

        words = []
        for segment in segments:
            for w in segment.words:
                words.append({
                    "word": w.word.strip(),
                    "start_ts": int(w.start * self.sample_rate),
                    "end_ts": int(w.end * self.sample_rate),
                    "confidence": w.probability,
                    "tag": "processed"
                })

        self._transcript = " ".join(item["word"] for item in words)
        self._word_locations = words

    def getTranscript(self) -> str:
        return self._transcript

    def getWordLocations(self) -> list:
        return self._word_locations

    def getWordConfidences(self) -> list:
        return [w.get("confidence", 1.0) for w in self._word_locations]
