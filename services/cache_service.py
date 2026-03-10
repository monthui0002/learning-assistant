"""Cache backends for external content query results."""

from __future__ import annotations

import json
import logging
import time
from typing import Protocol

try:
    import redis
except Exception:  # pragma: no cover - optional dependency runtime behavior
    redis = None

logger = logging.getLogger(__name__)


class CacheBackend(Protocol):
    """Interface for cache providers."""

    def get(self, key: str) -> str | None:
        """Get cached raw JSON value by key."""

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Set cached raw JSON value with TTL."""


class InMemoryCache:
    """Simple in-memory TTL cache."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, str]] = {}

    def get(self, key: str) -> str | None:
        item = self._store.get(key)
        if not item:
            return None
        expires_at, value = item
        if expires_at < time.time():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._store[key] = (time.time() + ttl_seconds, value)


class RedisCache:
    """Redis-backed cache implementation."""

    def __init__(self, redis_url: str) -> None:
        if redis is None:
            raise RuntimeError("redis package is not installed")
        self._client = redis.from_url(redis_url, decode_responses=True)

    def get(self, key: str) -> str | None:
        return self._client.get(key)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._client.setex(name=key, time=ttl_seconds, value=value)


def make_cache(redis_url: str | None) -> CacheBackend:
    """Build best available cache backend."""
    if redis_url:
        try:
            cache = RedisCache(redis_url)
            logger.info("Using Redis cache backend")
            return cache
        except Exception as exc:
            logger.warning("Redis unavailable (%s), falling back to in-memory cache", exc)
    logger.info("Using in-memory cache backend")
    return InMemoryCache()


def dumps_json(payload: dict | list) -> str:
    """JSON serialization helper."""
    return json.dumps(payload, ensure_ascii=False)


def loads_json(raw: str) -> dict | list:
    """JSON deserialization helper."""
    return json.loads(raw)
