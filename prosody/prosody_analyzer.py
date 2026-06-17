
import numpy as np
import torch
import parselmouth
from dataclasses import dataclass


@dataclass
class ProsodyResult:
    speech_rate: float = 0.0
    speech_rate_score: float = 0.0
    pause_count: int = 0
    pause_ratio: float = 0.0
    pause_score: float = 0.0
    pitch_mean: float = 0.0
    pitch_std: float = 0.0
    pitch_range: float = 0.0
    pitch_score: float = 0.0
    rhythm_score: float = 0.0
    prosody_score: float = 0.0


PROSODY_WEIGHTS = {
    "speech_rate": 0.30,
    "pause": 0.20,
    "pitch": 0.25,
    "rhythm": 0.25,
}


class ProsodyAnalyzer:

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate

    def analyze(self, audio, word_boundaries=None) -> ProsodyResult:
        try:
            if isinstance(audio, torch.Tensor):
                audio_np = audio.detach().cpu().numpy()
            else:
                audio_np = audio

            audio_1d = audio_np[0] if audio_np.ndim > 1 else audio_np
            audio_float64 = audio_1d.astype(np.float64)

            snd = parselmouth.Sound(audio_float64, sampling_frequency=self.sample_rate)
            duration = snd.get_total_duration()

            if duration < 0.1:
                return ProsodyResult()

            sr = self._compute_speech_rate(snd, duration, word_boundaries)
            pause = self._compute_pauses(snd, duration)
            pitch = self._compute_pitch(snd)
            rhythm = self._compute_rhythm(word_boundaries, duration)

            prosody_score = (
                PROSODY_WEIGHTS["speech_rate"] * sr["score"]
                + PROSODY_WEIGHTS["pause"] * pause["score"]
                + PROSODY_WEIGHTS["pitch"] * pitch["score"]
                + PROSODY_WEIGHTS["rhythm"] * rhythm["score"]
            )

            return ProsodyResult(
                speech_rate=sr["rate"],
                speech_rate_score=sr["score"],
                pause_count=pause["count"],
                pause_ratio=pause["ratio"],
                pause_score=pause["score"],
                pitch_mean=pitch["mean"],
                pitch_std=pitch["std"],
                pitch_range=pitch["range"],
                pitch_score=pitch["score"],
                rhythm_score=rhythm["score"],
                prosody_score=round(prosody_score, 1),
            )

        except Exception as e:
            print(f"Prosody analysis failed: {e}")
            return ProsodyResult()

    def _compute_speech_rate(self, snd, duration, word_boundaries):
        if word_boundaries and len(word_boundaries) > 0:
            num_words = len(word_boundaries)
            speaking_duration = sum(
                w["end"] - w["start"] for w in word_boundaries
                if w["end"] > w["start"]
            )
            if speaking_duration > 0:
                rate = num_words / speaking_duration
            else:
                rate = num_words / duration if duration > 0 else 0.0
        else:
            intensity = snd.to_intensity()
            time_step = 0.01
            times = np.arange(0, duration, time_step)
            values = [intensity.get_value(t) for t in times]
            active_frames = sum(1 for v in values if v > 10)
            speaking_duration = active_frames * time_step
            num_words = max(1, active_frames / 10)
            rate = num_words / speaking_duration if speaking_duration > 0 else 0.0

        ideal_min = 2.0
        ideal_max = 5.0
        if ideal_min <= rate <= ideal_max:
            score = 100.0
        elif rate < ideal_min:
            score = max(0.0, 100.0 * (rate / ideal_min))
        else:
            score = max(0.0, 100.0 * (ideal_max / rate))

        return {"rate": round(rate, 2), "score": round(score, 1)}

    def _compute_pauses(self, snd, duration):
        intensity = snd.to_intensity()
        time_step = 0.01
        times = np.arange(0, duration, time_step)
        values = np.array([intensity.get_value(t) for t in times])

        threshold = np.mean(values) * 0.1
        is_silent = values < threshold

        pause_count = 0
        pause_total = 0.0
        in_pause = False
        pause_start = 0.0

        for i, silent in enumerate(is_silent):
            t = times[i]
            if silent and not in_pause:
                in_pause = True
                pause_start = t
            elif not silent and in_pause:
                pause_duration = t - pause_start
                if pause_duration >= 0.2:
                    pause_count += 1
                    pause_total += pause_duration
                in_pause = False

        if in_pause:
            pause_duration = duration - pause_start
            if pause_duration >= 0.2:
                pause_count += 1
                pause_total += pause_duration

        ratio = pause_total / duration if duration > 0 else 0.0

        ideal_ratio = 0.15
        if ratio <= ideal_ratio:
            score = 100.0
        else:
            score = max(0.0, 100.0 * (1.0 - (ratio - ideal_ratio) / 0.35))

        return {"count": pause_count, "ratio": round(ratio, 3), "score": round(score, 1)}

    def _compute_pitch(self, snd):
        pitch = snd.to_pitch()
        pitch_values = pitch.selected_array["frequency"]
        voiced = pitch_values[pitch_values > 0]

        if len(voiced) < 2:
            return {"mean": 0.0, "std": 0.0, "range": 0.0, "score": 50.0}

        mean_f0 = float(np.mean(voiced))
        std_f0 = float(np.std(voiced))
        range_f0 = float(np.max(voiced) - np.min(voiced))

        ideal_std_min = 10.0
        ideal_std_max = 40.0
        if ideal_std_min <= std_f0 <= ideal_std_max:
            score = 100.0
        elif std_f0 < ideal_std_min:
            score = max(0.0, 100.0 * (std_f0 / ideal_std_min))
        else:
            score = max(0.0, 100.0 * (ideal_std_max / std_f0))

        return {
            "mean": round(mean_f0, 1),
            "std": round(std_f0, 1),
            "range": round(range_f0, 1),
            "score": round(score, 1),
        }

    def _compute_rhythm(self, word_boundaries, duration):
        if not word_boundaries or len(word_boundaries) < 3:
            return {"score": 50.0}

        durations = [
            w["end"] - w["start"]
            for w in word_boundaries
            if w["end"] > w["start"]
        ]

        if len(durations) < 3:
            return {"score": 50.0}

        mean_d = np.mean(durations)
        if mean_d == 0:
            return {"score": 50.0}

        cv = float(np.std(durations) / mean_d)

        ideal_cv_max = 0.4
        if cv <= ideal_cv_max:
            score = 100.0
        else:
            score = max(0.0, 100.0 * (ideal_cv_max / cv))

        return {"score": round(score, 1)}
