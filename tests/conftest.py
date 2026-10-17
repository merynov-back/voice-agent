import os

import pytest

from src.services.confidence_service import ConfidenceService

# src.config creates settings on import and fails without keys.
# Tests don't need real keys, placeholders are enough
for key in (
    "LIVEKIT_URL",
    "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET",
    "DEEPGRAM_API_KEY",
    "OPENAI_API_KEY",
    "ELEVEN_API_KEY",
):
    os.environ.setdefault(key, "test")


@pytest.fixture
def confidence_service() -> ConfidenceService:
    return ConfidenceService(low_threshold=0.6, high_threshold=0.8)
