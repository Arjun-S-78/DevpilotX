"""Application settings loaded from environment variables and `.env`."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed runtime configuration for DevPilot X."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "DevPilot X"
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = True

    # Default local SQLite DB allows immediate local startup when PostgreSQL
    # is not running yet; PostgreSQL (psycopg) is configured via DATABASE_URL.
    database_url: str = Field(
        default="sqlite:///./devpilot_dev.db",
        description="SQLAlchemy database connection string.",
    )

    secret_key: str = Field(
        default="devpilot-x-local-dev-secret-key-change-before-production",
        min_length=16,
        description="JWT signing secret.",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional AI provider configuration (never replaces deterministic analysis)
    ai_provider: str = "none"
    ai_api_key: str = ""
    ai_model: str = ""

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Normalize Postgres scheme to psycopg v3 driver when omitted."""
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
