from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


# infrastructure: runs checked model-written SQL against the business tables
class StoreQueryDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def run_readonly(self, sql: str) -> list[dict[str, Any]]:
        """Run SQL as the read-only role, inside a read-only transaction with a 5 second limit."""
        async with self.pool.connection() as conn, conn.transaction():
            await conn.execute("SET TRANSACTION READ ONLY")
            await conn.execute("SET LOCAL ROLE support_copilot_reader")
            await conn.execute("SET LOCAL statement_timeout = '5s'")
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(sql)
                return list(await cur.fetchall())
