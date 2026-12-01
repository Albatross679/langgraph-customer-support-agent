from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from runs.models import Run, RunRecord, RunState

RECORD_QUERY = """
SELECT r.payload, d.outcome
FROM support_runs r
LEFT JOIN refund_decisions d ON d.request_id = r.run_id
"""


# infrastructure: the support_runs, refund_decisions and thread_owners tables
class RunDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def create_run(self, run: Run) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(
                "INSERT INTO support_runs (run_id, payload) VALUES (%s, %s)",
                (run.run_id, Jsonb(run.model_dump(mode="json", exclude_none=True))),
            )

    async def get_run(self, run_id: str) -> RunRecord | None:
        async with self.pool.connection() as conn:
            result = await conn.execute(RECORD_QUERY + " WHERE r.run_id = %s", (run_id,))
            row = await result.fetchone()
        return _record(row) if row else None

    async def list_runs(
        self, status: RunState | None, limit: int, offset: int
    ) -> tuple[list[RunRecord], int]:
        """Return one page of runs, newest first, and how many runs match in total."""
        async with self.pool.connection() as conn:
            result = await conn.execute(
                RECORD_QUERY
                + """
                WHERE %(status)s::text IS NULL OR r.payload->>'status' = %(status)s
                ORDER BY (r.payload->>'created_at')::timestamptz DESC NULLS LAST, r.run_id
                LIMIT %(limit)s OFFSET %(offset)s
                """,
                {"status": status, "limit": limit, "offset": offset},
            )
            rows = await result.fetchall()
            result = await conn.execute(
                "SELECT count(*) FROM support_runs "
                "WHERE %(status)s::text IS NULL OR payload->>'status' = %(status)s",
                {"status": status},
            )
            total = (await result.fetchone())[0]
        return [_record(row) for row in rows], total

    async def claim_decision(self, run_id: str, decision: str) -> bool:
        """Record the first decision for a paused run. A replay of that same decision also passes."""
        async with self.pool.connection() as conn:
            result = await conn.execute(
                """
                WITH claimed AS (
                  UPDATE support_runs SET decision = %(decision)s, updated_at = now()
                  WHERE run_id = %(run_id)s AND decision IS NULL
                    AND payload->>'status' = 'awaiting_approval'
                  RETURNING decision
                )
                SELECT decision FROM claimed
                UNION ALL
                SELECT decision FROM support_runs WHERE run_id = %(run_id)s
                LIMIT 1
                """,
                {"run_id": run_id, "decision": decision},
            )
            row = await result.fetchone()
        return row is not None and row[0] == decision

    async def thread_owner(self, thread_id: str) -> str | None:
        async with self.pool.connection() as conn:
            result = await conn.execute(
                "SELECT owner FROM thread_owners WHERE thread_id = %s", (thread_id,)
            )
            row = await result.fetchone()
        return row[0] if row else None

    async def create_thread_owner(self, thread_id: str, owner: str) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(
                "INSERT INTO thread_owners (thread_id, owner) VALUES (%s, %s)", (thread_id, owner)
            )


def _record(row: tuple) -> RunRecord:
    return RunRecord(run=Run.model_validate(row[0]), refund_outcome=row[1])
