from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    bot_display_name: str = "MeetBot Notetaker"
    whisper_model: str = "base"
    output_dir: Path = Path("./output")
    google_credentials_file: Path | None = None
    google_token_file: Path | None = None
    enable_google_calendar: bool = False
    enable_gmail_drafts: bool = False

    def ensure_output_dir(self) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self.output_dir


def load_yaml_config(path: Path = Path("config.yaml")) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_settings() -> Settings:
    return Settings()
