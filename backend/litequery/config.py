"""Application configuration loaded from environment / .env."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> str:
    here = Path(__file__).resolve().parent.parent  # backend/
    return str(here / "data")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LITEQUERY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # core
    secret_key: str = "change-me-please-a-long-random-string"
    encryption_key: str = ""  # Fernet key; auto-generated if blank
    data_dir: str = _default_data_dir()
    meta_db_path: str = ""    # filled in model_validator
    vector_db_path: str = ""  # filled in model_validator

    # jwt
    jwt_alg: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    # limits / safety
    row_limit: int = 1000
    max_retry: int = 3
    query_timeout_seconds: int = 30
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # initial admin
    admin_username: str = "admin"
    admin_password: str = "admin123"

    # seed a ready-to-use demo datasource on first run
    seed_demo: bool = True

    # model
    mock_model: bool = True
    model_base_url: str = "http://127.0.0.1:8000/v1"
    model_api_key: str = "sk-no-key"
    model_name: str = "text2sql"
    embedding_name: str = "text2sql-embedding"
    model_timeout_seconds: int = 60

    # embedding dim (used by mock embedder + vector store)
    embedding_dim: int = 384

    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.vector_db_path).mkdir(parents=True, exist_ok=True)


def _build_settings() -> Settings:
    s = Settings()
    data = Path(s.data_dir)
    if not s.meta_db_path:
        s.meta_db_path = str(data / "litequery.db")
    if not s.vector_db_path:
        s.vector_db_path = str(data / "vectors")
    s.ensure_dirs()
    return s


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return _build_settings()


def reset_settings_cache() -> None:
    """For tests that mutate env."""
    get_settings.cache_clear()


def generate_encryption_key() -> str:
    """Helper to mint a Fernet key (run once, paste into .env)."""
    return _gen_fernet().decode()


def get_or_create_encryption_key() -> bytes:
    """Return the Fernet key bytes, generating+persisting one if absent.

    The persisted key lives under data_dir so encrypted credentials stay
    decryptable across restarts on a single machine.
    """
    s = get_settings()
    if s.encryption_key:
        return s.encryption_key.encode()
    key_file = Path(s.data_dir) / ".fernet_key"
    if key_file.exists():
        return key_file.read_bytes().strip()
    key = _gen_fernet()
    key_file.write_bytes(key)
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return key


def _gen_fernet() -> bytes:
    from cryptography.fernet import Fernet
    return Fernet.generate_key()
