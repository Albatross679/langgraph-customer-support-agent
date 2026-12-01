from health.health_check import HealthCheck


async def test_check_when_database_and_redis_answer(test_pool, test_redis):
    await HealthCheck(test_pool, test_redis).check()
