
import numpy as np
import torch
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class CharAlignment:
    char: str
    start: float
    end: float


@dataclass
class WordAlignment:
    word: str
    start: float
    end: float
    characters: List[CharAlignment] = field(default_factory=list)


@dataclass
class AlignmentResult:
    words: List[WordAlignment] = field(default_factory=list)
    language: str = "en"


class WhisperXAligner:

    def __init__(self, device: str = "cpu", compute_type: str = "int8"):
        self._device = device
        self._compute_type = compute_type
        self._pipeline = None
        self._align_models = {}

    def _load_pipeline(self):
        if self._pipeline is None:
            import whisperx
            self._pipeline = whisperx.load_model(
                "large-v3-turbo",
                device=self._device,
                compute_type=self._compute_type,
                asr_options={"word_timestamps": True},
            )

    def _load_align_model(self, language: str):
        if language not in self._align_models:
            import whisperx
            model, metadata = whisperx.load_align_model(
                language_code=language,
                device=self._device,
            )
            self._align_models[language] = (model, metadata)
        return self._align_models[language]

    def align(self, audio, reference_text: str, language: str = "en") -> Optional[AlignmentResult]:
        try:
            if isinstance(audio, torch.Tensor):
                audio_np = audio.detach().cpu().numpy()
            else:
                audio_np = audio

            audio_1d = audio_np[0].astype(np.float32) if audio_np.ndim > 1 else audio_np.astype(np.float32)

            self._load_pipeline()
            result = self._pipeline.transcribe(audio_1d, batch_size=1, language=language)

            if not result.get("segments"):
                return None

            align_model, metadata = self._load_align_model(language)
            import whisperx
            aligned = whisperx.align(
                result["segments"],
                align_model,
                metadata,
                audio_1d,
                self._device,
                return_char_alignments=True,
            )

            return self._parse_result(aligned, language)

        except Exception as e:
            print(f"WhisperX alignment failed: {e}")
            return None

    def _parse_result(self, aligned: dict, language: str) -> AlignmentResult:
        result = AlignmentResult(language=language)

        for segment in aligned.get("segments", []):
            for word_info in segment.get("words", []):
                word_text = word_info.get("word", "").strip()
                if not word_text:
                    continue

                char_alignments = []
                for char_info in word_info.get("chars", []):
                    char_alignments.append(CharAlignment(
                        char=char_info.get("char", ""),
                        start=char_info.get("start", 0.0),
                        end=char_info.get("end", 0.0),
                    ))

                result.words.append(WordAlignment(
                    word=word_text,
                    start=word_info.get("start", 0.0),
                    end=word_info.get("end", 0.0),
                    characters=char_alignments,
                ))

        return result
