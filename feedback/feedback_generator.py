
import json
import os
from typing import List

from feedback.error_detector import WordErrors
from phonemes.arpabet_to_ipa import ARPABET_TO_IPA


def _to_ipa(arpabet_token):
    if not arpabet_token:
        return ''
    return ARPABET_TO_IPA.get(arpabet_token, arpabet_token)


class FeedbackGenerator:

    def __init__(self, tips_path=None):
        if tips_path is None:
            tips_path = os.path.join(
                os.path.dirname(__file__), "pronunciation_tips.json"
            )

        with open(tips_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self._tips = data.get("tips", {})

    def _get_tip(self, error):
        if error.error_type == "substitution":
            key = f"{error.expected}→{error.actual}"
            if key in self._tips:
                return self._tips[key]
            if error.expected in self._tips:
                return self._tips[error.expected]
            return self._tips.get("default_sub", "")

        if error.error_type == "deletion":
            if error.expected in self._tips:
                return self._tips[error.expected]
            return self._tips.get("default_del", "")

        if error.error_type == "insertion":
            return self._tips.get("default_ins", "")

        return ""

    def _format_error(self, error):
        if error.error_type == "substitution":
            return f"Your {_to_ipa(error.expected)} sounded closer to {_to_ipa(error.actual)}"
        if error.error_type == "deletion":
            return f"The {_to_ipa(error.expected)} sound was missing"
        if error.error_type == "insertion":
            return f"An extra {_to_ipa(error.actual)} sound was added"
        return ""

    def generate_word_feedback(self, word_errors: WordErrors) -> dict:
        if not word_errors.errors:
            return {
                "word": word_errors.word,
                "score": word_errors.score,
                "errors": [],
                "feedback": "Great pronunciation!",
            }

        sorted_errors = sorted(word_errors.errors, key=lambda e: (-e.severity, e.position))

        parts = []
        tips_used = set()
        for error in sorted_errors[:3]:
            desc = self._format_error(error)
            tip = self._get_tip(error)
            if desc:
                if tip and tip not in tips_used:
                    parts.append(f"{desc}. {tip}")
                    tips_used.add(tip)
                else:
                    parts.append(desc)

        if len(sorted_errors) > 3:
            parts.append(f"and {len(sorted_errors) - 3} more issue(s)")

        feedback = ". ".join(parts) + "."

        return {
            "word": word_errors.word,
            "score": word_errors.score,
            "errors": [
                {
                    "error_type": e.error_type,
                    "expected": _to_ipa(e.expected),
                    "actual": _to_ipa(e.actual),
                    "position": e.position,
                    "severity": e.severity,
                }
                for e in word_errors.errors
            ],
            "feedback": feedback,
        }

    def generate_feedback(self, all_word_errors: List[WordErrors]) -> List[dict]:
        return [self.generate_word_feedback(we) for we in all_word_errors]
