from limits.limit_db import LimitDB


async def test_daily_run_limit_stores_the_default_once(test_pool):
    db = LimitDB(test_pool)
    assert await db.daily_run_limit(50) == 50
    assert await db.daily_run_limit(7) == 50
    assert await db.set_daily_run_limit(3) == 3
    assert await db.daily_run_limit(50) == 3
