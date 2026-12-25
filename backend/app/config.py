"""Application settings loaded from environment variables."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "QuickStock AI"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:3000"

    # Database (SQLite locally, Neon PostgreSQL in production)
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'quickstock.db').as_posix()}"

    # JWT Auth (override JWT_SECRET_KEY in production!)
    jwt_secret_key: str = "dev-only-change-me-in-production-quickstock-ai-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    # Paths
    artifacts_dir: Path = BACKEND_DIR / "artifacts"
    festivals_path: Path = BACKEND_DIR / "data" / "festivals.json"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


settings = Settings()
