import asyncio

from runs.run_db import RunDB
from tests.runs.sample_runs import PROPOSAL, run


async def test_create_and_get_run(test_pool):
    db = RunDB(test_pool)
    await db.create_run(run(message="Hello", customer_id=1))
    record = await db.get_run("run-1")
    assert record.run.message == "Hello"
    assert record.run.created_at == run().created_at
    assert record.refund_outcome is None
    assert await db.get_run("missing") is None


async def test_get_run_includes_the_committed_refund_outcome(test_pool):
    await RunDB(test_pool).create_run(run(status="completed"))
    async with test_pool.connection() as conn:
        await conn.execute(
            "INSERT INTO refund_decisions (request_id, order_number, approved, outcome) "
            "VALUES ('run-1', 'ORD-1001', true, 'The simulated refund was approved.')"
        )
    assert (await RunDB(test_pool).get_run("run-1")).refund_outcome == (
        "The simulated refund was approved."
    )


async def test_list_runs_when_filtered_and_paged_newest_first(test_pool):
    db = RunDB(test_pool)
    for run_id, status, created_at in [
        ("old", "completed", "2025-01-01T00:00:00Z"),
        ("new", "completed", "2025-01-03T00:00:00Z"),
        ("paused", "awaiting_approval", "2025-01-02T00:00:00Z"),
    ]:
        await db.create_run(run(run_id=run_id, status=status, created_at=created_at))
    records, total = await db.list_runs(None, 2, 0)
    assert [record.run.run_id for record in records] == ["new", "paused"]
    assert total == 3
    records, total = await db.list_runs("completed", 1, 1)
    assert [record.run.run_id for record in records] == ["old"]
    assert total == 2


async def test_claim_decision_when_two_clicks_race(test_pool):
    db = RunDB(test_pool)
    await db.create_run(run(status="awaiting_approval", proposed_refund=PROPOSAL))
    results = await asyncio.gather(
        db.claim_decision("run-1", "approve"), db.claim_decision("run-1", "reject")
    )
    assert sorted(results) == [False, True]
    winner = "approve" if results[0] else "reject"
    assert await db.claim_decision("run-1", winner)


async def test_claim_decision_when_run_is_not_paused(test_pool):
    db = RunDB(test_pool)
    await db.create_run(run(status="running"))
    assert not await db.claim_decision("run-1", "approve")
    assert not await db.claim_decision("missing", "approve")


async def test_thread_owner(test_pool):
    db = RunDB(test_pool)
    assert await db.thread_owner("thread-1") is None
    await db.create_thread_owner("thread-1", "customer:1")
    assert await db.thread_owner("thread-1") == "customer:1"
