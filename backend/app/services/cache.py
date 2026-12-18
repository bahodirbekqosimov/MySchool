"""Tiny Redis cache for content responses (content only changes when importers run)."""
import json
from collections.abc import Callable
from typing import Any

from app.config import get_settings
from app.redis_client import get_redis


def cached(key: str, build: Callable[[], Any]) -> Any:
    """Return the cached JSON value for key, or build it, store it and return it.

    Keys start with 'content:' so the importers can clear them all at once.
    """
    redis = get_redis()
    full_key = f"content:{key}"
    stored = redis.get(full_key)
    if stored is not None:
        return json.loads(stored)
    value = build()
    redis.set(full_key, json.dumps(value), ex=get_settings().content_cache_seconds)
    return value
