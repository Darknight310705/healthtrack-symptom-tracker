"""Application settings, read from environment variables.

There are no secrets in this project; the only setting is where the database
lives. See `.env.example` for the documented variables.
"""

import os
from dataclasses import dataclass
from functools import lru_cache

DEFAULT_DATABASE_URL = "sqlite:///./healthtrack.db"


@dataclass(frozen=True, slots=True)
class Settings:
    """Immutable runtime configuration."""

    database_url: str


@lru_cache
def get_settings() -> Settings:
    """Build settings once from the environment (cached for the process lifetime)."""
    return Settings(database_url=os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL))
