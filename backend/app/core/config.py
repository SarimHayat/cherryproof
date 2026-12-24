"""Application settings, read from environment variables or the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CHERRYPROOF_", env_file=REPO_ROOT / ".env", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    # repr=False keeps the password out of logs and error messages.
    database_url: str = Field(repr=False)
    test_database_url: str | None = Field(default=None, repr=False)
    # Signs access tokens. Anyone who knows it can sign in as anyone, so it has no default.
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    session_days: int = Field(default=7, ge=1, le=90)
    # Set to false once everyone who needs an account has one.
    allow_registration: bool = True
    # Uploaded resumes. Never put this inside a folder that a web server publishes.
    storage_dir: Path = REPO_ROOT / "storage"
    # Tesseract language data. Without it, scanned resumes are flagged instead of read.
    tessdata_dir: Path = REPO_ROOT / ".local" / "tessdata"
    # The language model used for matching. See scripts/download_model.py.
    model_dir: Path = REPO_ROOT / ".local" / "models" / "all-MiniLM-L6-v2"
    # Optional: our own model, which finds job titles, employers, degrees and schools in resumes.
    # Without it, written rules find them. See evaluation/README.md.
    reader_model_dir: Path = REPO_ROOT / ".local" / "models" / "resume-reader"
    # Optional: a model in Ollama that helps the assistant with questions its rules do not
    # understand. It only receives the question, never candidate data.
    ollama_model: str | None = None
    ollama_url: str = "http://127.0.0.1:11434"
    max_upload_mb: int = Field(default=10, ge=1, le=50)
    max_files_per_upload: int = Field(default=20, ge=1, le=100)
    # Keeps one account from filling the disk.
    max_storage_mb_per_account: int = Field(default=2000, ge=1)
    parse_timeout_seconds: int = Field(default=120, ge=5, le=600)


@lru_cache
def get_settings() -> Settings:
    return Settings()
