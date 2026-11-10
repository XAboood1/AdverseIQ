"""Server-side configuration; credentials are optional until a live request."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )
    groq_api_key: str = ""
    groq_model_id: Literal["openai/gpt-oss-120b"] = "openai/gpt-oss-120b"
    live_analysis_enabled: bool = True
    environment: Literal["development", "staging", "production"] = "development"
    frontend_url: str = "http://localhost:3000,http://127.0.0.1:3000"
    groq_timeout_seconds: float = Field(default=90, gt=0, le=180)
    analysis_concurrency: int = Field(default=2, ge=1, le=8)
    requests_per_minute: int = Field(default=5, ge=1, le=60)
    global_requests_per_day: int = Field(default=200, ge=1)
    pubmed_enabled: bool = True
    rxnav_enabled: bool = True
    max_body_bytes: int = Field(default=65536, ge=1024, le=262144)

    @model_validator(mode="after")
    def explicit_origins(self):
        origins = [v.strip() for v in self.frontend_url.split(",") if v.strip()]
        if not origins or any(
            v == "*" or not v.startswith(("https://", "http://")) for v in origins
        ):
            raise ValueError("FRONTEND_URL must list explicit HTTP(S) origins")
        if self.environment == "production" and any(
            not v.startswith("https://") for v in origins
        ):
            raise ValueError("Production frontend origins must use HTTPS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
