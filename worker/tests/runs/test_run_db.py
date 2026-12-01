from psycopg.types.json import Jsonb

from runs.models import RunUpdate
from runs.run_db import RunDB


async def insert_run(pool, run_id: str, status: str, decision: str | None = None) -> None:
    async with pool.connection() as conn:
        await conn.execute(
            "INSERT INTO support_runs (run_id, payload, decision) VALUES (%s, %s, %s)",
            (
                run_id,
                Jsonb(
                    {
                        "run_id": run_id,
                        "thread_id": f"t-{run_id}",
                        "status": status,
                        "message": "m",
                        "answer": "old",
                    }
                ),
                decision,
            ),
        )


async def test_update_run_merges_only_the_set_fields(test_pool):
    await insert_run(test_pool, "run-1", "running")
    db = RunDB(test_pool)
    await db.update_run("run-1", RunUpdate(status="completed", error=None))
    stored = await db.get_run("run-1")
    assert stored.run.status == "completed"
    assert stored.run.answer == "old"
    assert stored.run.message == "m"


async def test_unfinished_runs(test_pool):
    for run_id, status, decision in [
        ("queued", "queued", None),
        ("running", "running", None),
        ("paused", "awaiting_approval", None),
        ("decided", "awaiting_approval", "approve"),
        ("done", "completed", "approve"),
    ]:
        await insert_run(test_pool, run_id, status, decision)
    found = {
        stored.run.run_id: stored.decision for stored in await RunDB(test_pool).unfinished_runs()
    }
    assert found == {"queued": None, "running": None, "decided": "approve"}
