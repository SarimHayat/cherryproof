"""Application settings, read from environment variables or the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TALENTMATCH_", env_file=REPO_ROOT / ".env", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    # repr=False keeps the password out of logs and error messages.
    database_url: str = Field(repr=False)
    test_database_url: str | None = Field(default=None, repr=False)
    # Signs access tokens. Anyone who knows it can sign in as anyone, so it has no default.
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    session_days: int = Field(default=7, ge=1, le=90)


@lru_cache
def get_settings() -> Settings:
    return Settings()
