from pathlib import Path
from typing import Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    LIVEKIT_URL: str
    LIVEKIT_API_KEY: str
    LIVEKIT_API_SECRET: str
    DEEPGRAM_API_KEY: str
    OPENAI_API_KEY: str
    # the ElevenLabs plugin expects ELEVEN_API_KEY, not ELEVENLABS_API_KEY
    ELEVEN_API_KEY: str

    STT_LANGUAGE: str = "en-US"
    LLM_MODEL: str = "gpt-4o-mini"

    CONFIDENCE_LOW_THRESHOLD: float = Field(default=0.6, ge=0.0, le=1.0)
    CONFIDENCE_HIGH_THRESHOLD: float = Field(default=0.8, ge=0.0, le=1.0)
    # nova-3 rarely gives a low score on a normal mic,
    # so for demos the real value can be replaced with a fixed one
    DEMO_FORCE_CONFIDENCE: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent.parent / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    @model_validator(mode="after")
    def check_thresholds(self) -> "Settings":
        if self.CONFIDENCE_LOW_THRESHOLD > self.CONFIDENCE_HIGH_THRESHOLD:
            raise ValueError("CONFIDENCE_LOW_THRESHOLD must not be greater than CONFIDENCE_HIGH_THRESHOLD")
        return self


settings = Settings()
