import json
from typing import Any

from redis.asyncio import Redis

EXPIRES_IN_SECONDS = 300


# infrastructure: recent SQL results in Redis
class ResultCache:
    def __init__(self, redis: Redis):
        self.redis = redis

    async def get(self, key: str) -> list[dict[str, Any]] | None:
        value = await self.redis.get(key)
        return None if value is None else json.loads(value)

    async def set(self, key: str, rows: list[dict[str, Any]]) -> None:
        await self.redis.set(key, json.dumps(rows, default=str), ex=EXPIRES_IN_SECONDS)
