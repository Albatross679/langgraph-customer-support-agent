from redis.asyncio import Redis
from redis.asyncio.lock import Lock

JOB_TIMEOUT_SECONDS = 500
# The lock must outlive the longest job, so a slow job never shares its thread with another.
LOCK_TIMEOUT_SECONDS = JOB_TIMEOUT_SECONDS + 30
LOCK_WAIT_SECONDS = 180


# infrastructure: one run at a time per conversation thread, held in Redis
class ThreadLock:
    def __init__(self, redis: Redis):
        self.redis = redis

    def hold(self, thread_id: str) -> Lock:
        return self.redis.lock(
            _key(thread_id), timeout=LOCK_TIMEOUT_SECONDS, blocking_timeout=LOCK_WAIT_SECONDS
        )

    async def is_held(self, thread_id: str) -> bool:
        return bool(await self.redis.exists(_key(thread_id)))


def _key(thread_id: str) -> str:
    return f"thread-lock:{thread_id}"
