from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[3]  # faceattend-ai/backend
PROJECT_ROOT = BASE_DIR.parent  # faceattend-ai


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "QuickAttend"
    APP_ENV: str = "development"
    DEBUG: bool = True

    SECRET_KEY: str = "dev-only-secret-key-change-in-production-64-bytes-long"
    JWT_SECRET_KEY: str = "dev-only-jwt-secret-key-change-in-production-64-bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Fernet key (base64 urlsafe 32 bytes). If empty, derived deterministically from SECRET_KEY in dev.
    BIOMETRIC_ENCRYPTION_KEY: str = ""

    # Default to SQLite in local dev if PostgreSQL isn't configured; Docker Compose sets PostgreSQL URL.
    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'database' / 'faceattend.db').as_posix()}"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    FACE_SIMILARITY_THRESHOLD: float = 0.58
    FACE_MIN_QUALITY_SCORE: float = 0.45
    LIVENESS_REQUIRED: bool = True
    LIVENESS_MIN_SCORE: float = 0.52
    STORE_RAW_FACE_IMAGES: bool = False
    BIOMETRIC_RETENTION_DAYS: int = 365

    RATE_LIMIT_LOGIN: str = "20/minute"
    RATE_LIMIT_RECOGNIZE: str = "120/minute"

    UPLOAD_DIR: str = str(PROJECT_ROOT / "uploads")
    BACKUP_DIR: str = str(PROJECT_ROOT / "uploads" / "backups")

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @field_validator("UPLOAD_DIR", "BACKUP_DIR", mode="before")
    @classmethod
    def ensure_path_str(cls, v: str) -> str:
        return str(v)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(os.path.join(settings.UPLOAD_DIR, "profiles"), exist_ok=True)
    os.makedirs(settings.BACKUP_DIR, exist_ok=True)
    os.makedirs(PROJECT_ROOT / "database", exist_ok=True)
    return settings
