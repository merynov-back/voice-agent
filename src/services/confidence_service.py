from enum import Enum
from typing import Optional


class ConfidenceLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


GUIDANCE = {
    ConfidenceLevel.LOW: (
        "The transcript is probably wrong. Do NOT guess what the user meant, "
        "politely ask them to repeat or rephrase."
    ),
    ConfidenceLevel.MEDIUM: (
        "The transcript may contain mistakes. Answer, but first briefly confirm "
        "what you understood in your own words, like 'Just to check, you want <...>?'"
    ),
    ConfidenceLevel.HIGH: "The transcript is reliable. Respond normally.",
}


class ConfidenceService:
    def __init__(
        self,
        low_threshold: float,
        high_threshold: float,
        forced_confidence: Optional[float] = None,
    ):
        if not 0.0 <= low_threshold <= high_threshold <= 1.0:
            raise ValueError(
                f"Expected 0.0 <= low <= high <= 1.0, got low={low_threshold}, high={high_threshold}"
            )
        self.low_threshold = low_threshold
        self.high_threshold = high_threshold
        self.forced_confidence = forced_confidence

    def resolve(self, confidence: Optional[float]) -> Optional[float]:
        if self.forced_confidence is not None:
            return self.forced_confidence
        return confidence

    def classify(self, confidence: float) -> ConfidenceLevel:
        # the level is decided in code, not in the prompt: LLMs get confused right at the thresholds
        if confidence < self.low_threshold:
            return ConfidenceLevel.LOW
        if confidence >= self.high_threshold:
            return ConfidenceLevel.HIGH
        return ConfidenceLevel.MEDIUM

    @staticmethod
    def build_note(confidence: float, level: ConfidenceLevel) -> str:
        return (
            f"Speech recognition confidence for the user's last message: "
            f"{confidence:.2f} ({level.value}). {GUIDANCE[level]}"
        )
