"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized, validated settings for the AI Help Desk Agent."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application metadata
    app_name: str = "AI Help Desk Agent"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Persistence
    database_path: str = "./data/helpdesk.db"
    seed_kb_on_startup: bool = True

    # RAG Engine settings
    rag_top_k: int = Field(default=4, ge=1, le=20)
    rag_min_score: float = Field(default=0.08, ge=0.0, le=1.0)
    rag_confidence_threshold: float = Field(default=0.18, ge=0.0, le=1.0)
    rag_chunk_size: int = Field(default=1400, ge=150, le=4000)
    rag_chunk_overlap: int = Field(default=120, ge=0, le=500)

    # Optional LLM settings (Anthropic Claude)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    llm_max_tokens: int = Field(default=600, ge=64, le=4096)
    llm_temperature: float = Field(default=0.2, ge=0.0, le=1.0)
    llm_timeout_seconds: float = Field(default=25.0, ge=1.0, le=120.0)

    # Optional API key protection (blank = disabled for local dev)
    api_key: str = ""

    # User Authentication (JWT + scrypt hashed passwords in SQLite)
    jwt_secret_key: str = "dev-only-change-this-secret-in-production-helpdesk-2026"
    jwt_expire_minutes: int = Field(default=1440, ge=15, le=43200)

    # CORS
    cors_origins: str = "*"

    # Support agent automation flags
    auto_create_on_low_confidence: bool = True
    auto_create_on_escalation: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def resolved_db_path(self) -> Path:
        return Path(self.database_path).expanduser()

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
