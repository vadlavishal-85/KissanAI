"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = Field(default="KisanAI", description="Application display name.")
    APP_VERSION: str = Field(default="1.0.0", description="Semantic API version.")
    APP_ENV: str = Field(
        default="development",
        description="Runtime environment (development, staging, production).",
    )
    DEBUG: bool = Field(default=True, description="Enable debug mode.")
    API_PREFIX: str = Field(default="/api", description="Base prefix for API routes.")

    # Placeholder only for future LLM integration phases (never commit real secrets).
    GEMINI_API_KEY: str = Field(
        default="",
        description="Placeholder API key for future Gemini API integration.",
    )

    # Allowed origins for future React + Vite frontend integration.
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        description="Origins permitted by CORS middleware.",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
