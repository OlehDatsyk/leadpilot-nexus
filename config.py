"""
LeadPilot Nexus - Application configuration.

All configuration is read from environment variables (loaded from a local
.env file via python-dotenv when present). Nothing here contains real
secrets -- see .env.example for the list of variables the app understands.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load .env if present. On Render (and other real deployments) the
# environment variables are provided by the platform instead, so a missing
# .env file is completely fine and must not raise an error.
load_dotenv(BASE_DIR / ".env")


def _get_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _get_list(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip().lower() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "LeadPilot Nexus"
    author: str = "Oleh Datsyk"
    app_env: str = os.getenv("APP_ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    # Server
    port: int = int(os.getenv("PORT", "8000"))

    # Database
    database_url: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'leadpilot.db').as_posix()}"
    )

    # AI provider keys (never logged, never sent to the frontend)
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "").strip()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()

    # AI provider models
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    provider_priority: list[str] = field(
        default_factory=lambda: _get_list(
            "AI_PROVIDER_PRIORITY", "openai,anthropic,gemini,groq"
        )
    )

    # Cost / safety controls
    max_prompt_chars: int = 12000
    max_csv_rows: int = 2000
    max_provider_attempts: int = 3
    ai_request_timeout_seconds: float = 30.0


settings = Settings()
