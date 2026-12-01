from arq.connections import ArqRedis
from psycopg_pool import AsyncConnectionPool


# infrastructure: reachability of PostgreSQL and Redis
class HealthCheck:
    def __init__(self, pool: AsyncConnectionPool, redis: ArqRedis):
        self.pool = pool
        self.redis = redis

    async def check(self) -> None:
        """Raise when Redis or the migrated run table cannot be reached."""
        await self.redis.ping()
        async with self.pool.connection() as conn:
            await conn.execute("SELECT run_id FROM support_runs LIMIT 1")
