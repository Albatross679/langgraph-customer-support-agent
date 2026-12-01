from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from runs.models import Run, RunUpdate, StoredRun


# infrastructure: the support_runs table
class RunDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def get_run(self, run_id: str) -> StoredRun | None:
        async with self.pool.connection() as conn:
            result = await conn.execute(
                "SELECT payload, decision FROM support_runs WHERE run_id = %s", (run_id,)
            )
            row = await result.fetchone()
        return StoredRun(run=Run.model_validate(row[0]), decision=row[1]) if row else None

    async def update_run(self, run_id: str, update: RunUpdate) -> None:
        """Merge the explicitly set fields into the stored run in one statement."""
        values = update.model_dump(mode="json", exclude_unset=True)
        async with self.pool.connection() as conn:
            await conn.execute(
                "UPDATE support_runs SET payload = payload || %s, updated_at = now() "
                "WHERE run_id = %s",
                (Jsonb(values), run_id),
            )

    async def unfinished_runs(self) -> list[StoredRun]:
        """Runs a worker must still start or finish: queued, running, or decided but paused."""
        async with self.pool.connection() as conn:
            result = await conn.execute(
                """
                SELECT payload, decision FROM support_runs
                WHERE payload->>'status' IN ('queued', 'running')
                   OR (payload->>'status' = 'awaiting_approval' AND decision IS NOT NULL)
                """
            )
            rows = await result.fetchall()
        return [StoredRun(run=Run.model_validate(row[0]), decision=row[1]) for row in rows]
