"""Shared Redis client."""
from functools import lru_cache

from redis import Redis

from app.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """Return one Redis client for the whole app (strings decoded as UTF-8)."""
    return Redis.from_url(get_settings().redis_url, decode_responses=True)
