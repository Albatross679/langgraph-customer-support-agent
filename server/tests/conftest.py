import os

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from psycopg_pool import AsyncConnectionPool

from tests.migrated_database import create_migrated_database, drop_database


@pytest.fixture
async def test_pool():
    """A pool on a fresh, migrated, seeded database. Needs TEST_DATABASE_URL."""
    admin_url = os.environ.get("TEST_DATABASE_URL")
    if not admin_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    url = await create_migrated_database(admin_url, seed=True)
    pool = AsyncConnectionPool(url, min_size=1, max_size=4, open=False)
    await pool.open(wait=True)
    try:
        yield pool
    finally:
        await pool.close()
        await drop_database(admin_url, url)


@pytest.fixture
async def test_redis():
    """An ARQ Redis connection on an emptied database. Needs TEST_REDIS_URL."""
    url = os.environ.get("TEST_REDIS_URL")
    if not url:
        pytest.skip("TEST_REDIS_URL is not set")
    redis = await create_pool(RedisSettings.from_dsn(url))
    await redis.flushdb()
    try:
        yield redis
    finally:
        await redis.flushdb()
        await redis.aclose()
