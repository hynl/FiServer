"""Redis cache client with typed helpers."""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from fiserver.config import settings


class CacheClient:
    def __init__(self, client: aioredis.Redis) -> None:
        self._client = client

    async def get(self, key: str) -> Any | None:
        raw = await self._client.get(key)
        return json.loads(raw) if raw is not None else None

    async def set(self, key: str, value: Any, ttl: int = 300) -> None:
        await self._client.setex(key, ttl, json.dumps(value, default=str))

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def exists(self, key: str) -> bool:
        return bool(await self._client.exists(key))

    async def close(self) -> None:
        await self._client.aclose()


_cache_client: CacheClient | None = None


async def get_cache() -> CacheClient:
    """Return the singleton Redis cache client."""
    global _cache_client
    if _cache_client is None:
        redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        _cache_client = CacheClient(redis)
    return _cache_client
