import os

import pytest
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

from tests.migrated_database import create_migrated_database, drop_database


@pytest.fixture
async def test_pool():
    """An autocommit pool, as in the worker, on a fresh migrated and seeded database.

    Needs TEST_DATABASE_URL.
    """
    admin_url = os.environ.get("TEST_DATABASE_URL")
    if not admin_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    url = await create_migrated_database(admin_url, seed=True)
    pool = AsyncConnectionPool(
        url, min_size=1, max_size=10, open=False, kwargs={"autocommit": True}
    )
    await pool.open(wait=True)
    try:
        yield pool
    finally:
        await pool.close()
        await drop_database(admin_url, url)


@pytest.fixture
async def test_redis():
    """A Redis connection on an emptied database. Needs TEST_REDIS_URL."""
    url = os.environ.get("TEST_REDIS_URL")
    if not url:
        pytest.skip("TEST_REDIS_URL is not set")
    redis = Redis.from_url(url)
    await redis.flushdb()
    try:
        yield redis
    finally:
        await redis.flushdb()
        await redis.aclose()
