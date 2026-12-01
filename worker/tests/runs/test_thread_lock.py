import pytest
from redis.exceptions import LockError

from runs.thread_lock import ThreadLock


async def test_hold_marks_the_thread_until_released(test_redis):
    lock = ThreadLock(test_redis)
    async with lock.hold("thread-1"):
        assert await lock.is_held("thread-1")
        assert not await lock.is_held("thread-2")
    assert not await lock.is_held("thread-1")


async def test_hold_when_another_worker_holds_the_thread(test_redis):
    lock = ThreadLock(test_redis)
    async with lock.hold("thread-1"):
        busy = test_redis.lock("thread-lock:thread-1", timeout=5, blocking_timeout=0.1)
        with pytest.raises(LockError):
            async with busy:
                pass
