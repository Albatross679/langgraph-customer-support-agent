"""A worker that dies after committing a refund but before checkpointing must not refund twice."""

import asyncio

import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command

from refunds.logic import APPROVED
from refunds.refund_actions import RefundActions
from refunds.refund_db import RefundDB
from runs.support_graph import build_support_graph
from tests.runs.steps_with_fakes import StepsWithFakes


class HangAfterCommitRefundDB(RefundDB):
    """Commits the decision, then hangs before the graph can checkpoint the refund node."""

    def __init__(self, pool):
        super().__init__(pool)
        self.committed = asyncio.Event()

    async def record_decision(self, proposal, approved, request_id):
        outcome = await super().record_decision(proposal, approved, request_id)
        self.committed.set()
        await asyncio.sleep(3600)
        return outcome


async def count(pool, sql: str) -> int:
    async with pool.connection() as conn:
        return (await (await conn.execute(sql)).fetchone())[0]


async def test_crash_after_commit_before_checkpoint_replays_the_action_once(test_pool):
    checkpointer = AsyncPostgresSaver(test_pool)
    await checkpointer.setup()
    config = {"configurable": {"thread_id": "crash-thread"}}

    hanging_db = HangAfterCommitRefundDB(test_pool)
    crashing = StepsWithFakes("refund")
    crashing.steps.refund_actions = RefundActions(hanging_db)
    graph = build_support_graph(crashing.steps, checkpointer)
    await graph.ainvoke({"run_id": "run-1", "message": "Refund ORD-1001"}, config)
    resume = asyncio.create_task(graph.ainvoke(Command(resume="approve"), config))
    await asyncio.wait_for(hanging_db.committed.wait(), timeout=10)
    # The worker dies here: the refund is committed but its node never finished.
    resume.cancel()
    with pytest.raises(asyncio.CancelledError):
        await resume

    # A new graph and checkpointer instance, as a restarted worker would build.
    restarted = StepsWithFakes("refund")
    restarted.steps.refund_actions = RefundActions(RefundDB(test_pool))
    recovered = build_support_graph(restarted.steps, AsyncPostgresSaver(test_pool))
    await recovered.ainvoke(Command(resume="approve"), config)
    snapshot = await recovered.aget_state(config)
    assert not snapshot.next
    assert snapshot.values["answer"] == APPROVED
    assert await count(test_pool, "SELECT count(*) FROM refund_actions") == 1
    assert await count(test_pool, "SELECT count(*) FROM refund_decisions") == 1
