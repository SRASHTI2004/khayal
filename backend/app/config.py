"""Application configuration for Khayal."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Runtime configuration loaded from environment variables with safe defaults."""

    app_name: str = "Khayal"
    port: int = int(os.getenv("PORT", "3000"))
    db_path: str = os.getenv("KHAYAL_DB_PATH", str(Path(__file__).resolve().parent.parent.parent / "khayal.db"))
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    uploads_dir: str = os.getenv("KHAYAL_UPLOADS_DIR", str(Path(__file__).resolve().parent.parent.parent / "uploads"))

    @property
    def ai_enabled(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"


def get_settings() -> Settings:
    """Return fresh settings reflecting current environment variables."""
    return Settings(
        port=int(os.getenv("PORT", "3000")),
        db_path=os.getenv(
            "KHAYAL_DB_PATH",
            str(Path(__file__).resolve().parent.parent.parent / "khayal.db"),
        ),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        uploads_dir=os.getenv(
            "KHAYAL_UPLOADS_DIR",
            str(Path(__file__).resolve().parent.parent.parent / "uploads"),
        ),
    )
