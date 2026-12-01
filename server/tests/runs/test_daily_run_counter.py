from runs.daily_run_counter import DailyRunCounter


async def test_claim_until_the_limit_then_expire(test_redis):
    counter = DailyRunCounter(test_redis)
    assert await counter.claim("daily:runs:2025-01-02", 2, 15)
    assert await counter.claim("daily:runs:2025-01-02", 2, 15)
    assert not await counter.claim("daily:runs:2025-01-02", 2, 15)
    assert await test_redis.get("daily:runs:2025-01-02") == b"2"
    assert 0 < await test_redis.ttl("daily:runs:2025-01-02") <= 15
