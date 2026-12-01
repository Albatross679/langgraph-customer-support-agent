from psycopg_pool import AsyncConnectionPool


# infrastructure: the runtime_settings table
class LimitDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def daily_run_limit(self, default: int) -> int:
        """Return the stored limit, storing the default first when none exists yet."""
        async with self.pool.connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                WITH inserted AS (
                  INSERT INTO runtime_settings (key, value) VALUES ('daily_run_limit', %s)
                  ON CONFLICT (key) DO NOTHING
                  RETURNING value
                )
                SELECT value FROM inserted
                UNION ALL
                SELECT value FROM runtime_settings WHERE key = 'daily_run_limit'
                LIMIT 1
                """,
                (default,),
            )
            row = await cur.fetchone()
        return int(row[0])

    async def set_daily_run_limit(self, limit: int) -> int:
        async with self.pool.connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO runtime_settings (key, value) VALUES ('daily_run_limit', %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                RETURNING value
                """,
                (limit,),
            )
            row = await cur.fetchone()
        return int(row[0])
