from __future__ import annotations

import os
import secrets
from pathlib import Path
from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = BASE_DIR / "storage"
DATA_DIR.mkdir(parents=True, exist_ok=True)
STORAGE_DIR.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret(filename: str, generator) -> str:
    path = DATA_DIR / filename
    if path.exists():
        val = path.read_text(encoding="utf-8").strip()
        if val:
            return val
    val = generator()
    path.write_text(val, encoding="utf-8")
    return val


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Roblox AI Video Studio"
    APP_VERSION: str = "1.0.0"

    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'roblox_studio.db').as_posix()}"
    JWT_SECRET_KEY: str = ""
    FERNET_MASTER_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    STORAGE_BACKEND: str = "local"
    STORAGE_DIR: str = str(STORAGE_DIR)
    S3_BUCKET: str = ""
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""

    MAX_CONCURRENCY: int = 2
    MAX_JOB_RETRIES: int = 3
    RATE_LIMIT_PER_MINUTE: int = 180

    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    FAL_API_KEY: str = ""
    REPLICATE_API_TOKEN: str = ""
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    def model_post_init(self, __context) -> None:
        if not self.JWT_SECRET_KEY:
            self.JWT_SECRET_KEY = _load_or_create_secret(
                ".jwt_secret", lambda: secrets.token_hex(32)
            )
        if not self.FERNET_MASTER_KEY:
            self.FERNET_MASTER_KEY = _load_or_create_secret(
                ".fernet_key", lambda: Fernet.generate_key().decode("utf-8")
            )


settings = Settings()
