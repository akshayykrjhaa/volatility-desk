"""Runtime settings, read once from the environment."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    cors_origins: tuple[str, ...]
    cache_ttl_seconds: int
    rate_limit_per_minute: int


def load_settings() -> Settings:
    origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    return Settings(
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "900")),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "60")),
    )


settings = load_settings()
