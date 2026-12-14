import json
from typing import Any
from redis.asyncio import Redis

from app.config import get_settings


class RedisStore:
    """Thin wrapper over Redis supporting real Redis 7 or in-memory test FakeRedis."""

    def __init__(self, client: Redis | None = None) -> None:
        self._client = client

    async def get_client(self) -> Redis:
        if self._client is None:
            settings = get_settings()
            self._client = Redis.from_url(settings.redis_url, decode_responses=True)
        return self._client

    async def set_json(self, key: str, value: dict[str, Any], ex: int | None = None) -> None:
        client = await self.get_client()
        await client.set(key, json.dumps(value), ex=ex)

    async def get_json(self, key: str) -> dict[str, Any] | None:
        client = await self.get_client()
        raw = await client.get(key)
        return json.loads(raw) if raw else None

    async def ttl(self, key: str) -> int:
        client = await self.get_client()
        return int(await client.ttl(key))

    async def acquire_lock(self, key: str, value: str, ex: int = 900) -> bool:
        client = await self.get_client()
        res = await client.set(key, value, nx=True, ex=ex)
        return bool(res)

    async def get(self, key: str) -> str | None:
        client = await self.get_client()
        return await client.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        client = await self.get_client()
        await client.set(key, value, ex=ex)

    async def delete(self, key: str) -> None:
        client = await self.get_client()
        await client.delete(key)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()


redis_store = RedisStore()
