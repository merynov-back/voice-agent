import pytest
from pydantic import ValidationError

from src.config import Settings

KEYS = {
    "LIVEKIT_URL": "wss://test.livekit.cloud",
    "LIVEKIT_API_KEY": "key",
    "LIVEKIT_API_SECRET": "secret",
    "DEEPGRAM_API_KEY": "dg",
    "OPENAI_API_KEY": "openai",
    "ELEVEN_API_KEY": "eleven",
}


def make_settings(**overrides) -> Settings:
    # _env_file=None so the local .env doesn't affect tests
    return Settings(_env_file=None, **{**KEYS, **overrides})


class TestSettings:
    def test_defaults(self):
        settings = make_settings()
        assert settings.CONFIDENCE_LOW_THRESHOLD == 0.6
        assert settings.CONFIDENCE_HIGH_THRESHOLD == 0.8
        assert settings.DEMO_FORCE_CONFIDENCE is None
        assert settings.STT_LANGUAGE == "en-US"

    def test_empty_env_value_means_default(self, monkeypatch):
        monkeypatch.setenv("DEMO_FORCE_CONFIDENCE", "")
        assert make_settings().DEMO_FORCE_CONFIDENCE is None

    def test_reads_env(self, monkeypatch):
        monkeypatch.setenv("DEMO_FORCE_CONFIDENCE", "0.35")
        monkeypatch.setenv("CONFIDENCE_LOW_THRESHOLD", "0.5")
        assert make_settings().DEMO_FORCE_CONFIDENCE == 0.35
        assert make_settings().CONFIDENCE_LOW_THRESHOLD == 0.5

    @pytest.mark.parametrize("value", ["abc", "1.5", "-0.1"])
    def test_bad_confidence(self, value):
        with pytest.raises(ValidationError):
            make_settings(DEMO_FORCE_CONFIDENCE=value)

    def test_low_greater_than_high(self):
        with pytest.raises(ValidationError):
            make_settings(CONFIDENCE_LOW_THRESHOLD=0.9, CONFIDENCE_HIGH_THRESHOLD=0.5)

    def test_missing_key(self, monkeypatch):
        monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
        keys = {k: v for k, v in KEYS.items() if k != "ELEVEN_API_KEY"}
        with pytest.raises(ValidationError, match="ELEVEN_API_KEY"):
            Settings(_env_file=None, **keys)
