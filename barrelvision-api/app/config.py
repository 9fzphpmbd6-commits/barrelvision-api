"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./barrel_vision.db",
    )
    # For async SQLAlchemy, convert postgres:// → postgresql+asyncpg://
    # and sqlite → sqlite+aiosqlite
    CORS_ORIGINS: list[str] = ["*"]
    PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 200
    CURRENT_SEASON: int = 2025

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
