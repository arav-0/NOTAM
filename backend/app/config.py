"""Application configuration supporting zero-setup SQLite, .env persistence, and PostgreSQL/PostGIS."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, set_key

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"


@dataclass
class Settings:
    app_name: str = "NOTAM Intelligence"
    app_version: str = "1.1.0"
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./notam_intelligence.db")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    llm_provider: str = os.getenv("LLM_PROVIDER", "template")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "tfidf")
    sentence_transformer_model: str = os.getenv(
        "SENTENCE_TRANSFORMER_MODEL", "all-MiniLM-L6-v2"
    )
    map_tile_url: str = os.getenv("MAP_TILE_URL", "")
    map_api_key: str = os.getenv("MAP_API_KEY", "")
    monitor_poll_interval_seconds: int = int(
        os.getenv("MONITOR_POLL_INTERVAL_SECONDS", "30")
    )

    def load_from_env_file(self) -> None:
        if not ENV_FILE.exists():
            return
        vals = dotenv_values(ENV_FILE)
        if vals.get("LLM_PROVIDER"):
            self.llm_provider = str(vals["LLM_PROVIDER"])
        if vals.get("OPENAI_API_KEY") is not None:
            self.openai_api_key = str(vals.get("OPENAI_API_KEY") or "")
        if vals.get("GEMINI_API_KEY") is not None:
            self.gemini_api_key = str(vals.get("GEMINI_API_KEY") or "")
        if vals.get("EMBEDDING_PROVIDER"):
            self.embedding_provider = str(vals["EMBEDDING_PROVIDER"])
        if vals.get("MAP_TILE_URL") is not None:
            self.map_tile_url = str(vals.get("MAP_TILE_URL") or "")
        if vals.get("MAP_API_KEY") is not None:
            self.map_api_key = str(vals.get("MAP_API_KEY") or "")

    def save_to_env_file(self, updates: dict[str, str]) -> None:
        if not ENV_FILE.exists():
            ENV_FILE.write_text("", encoding="utf-8")
        for key, value in updates.items():
            set_key(str(ENV_FILE), key, value)
        self.load_from_env_file()


settings = Settings()
settings.load_from_env_file()
