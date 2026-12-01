import asyncio
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from redis.exceptions import ConnectionError as RedisConnectionError

from runs.errors import RunNotOwnedError
from runs.models import RecoverAgentJob, ResumeAgentJob, Run, RunAgentJob
from runs.run_actions import RunActions
from runs.support_graph import build_support_graph
from tests.runs.fake_run_db import FakeRunDB
from tests.runs.fake_run_queue import FakeRunQueue
from tests.runs.fake_thread_lock import FakeThreadLock
from tests.runs.steps_with_fakes import StepsWithFakes


def run(run_id: str = "run-1", thread_id: str = "thread-1", **values) -> Run:
    return Run(
        run_id=run_id, thread_id=thread_id, status="queued", message="Refund ORD-1001", **values
    )


def actions(graph, db: FakeRunDB, lock: FakeThreadLock | None = None) -> RunActions:
    return RunActions(graph, db, lock or FakeThreadLock(), FakeRunQueue())


def job(run_id: str = "run-1", thread_id: str = "thread-1") -> RunAgentJob:
    return RunAgentJob(run_id=run_id, thread_id=thread_id, message="Refund ORD-1001")


async def test_run_then_resume_a_refund():
    db = FakeRunDB([run()])
    graph = build_support_graph(StepsWithFakes("refund").steps, InMemorySaver())
    run_actions = actions(graph, db)
    paused = await run_actions.run(job())
    assert paused.status == "awaiting_approval"
    assert db.runs["run-1"].proposed_refund.amount_cents == 2999
    finished = await run_actions.resume(
        ResumeAgentJob(run_id="run-1", thread_id="thread-1", decision="reject")
    )
    assert finished.status == "completed"
    assert db.runs["run-1"].answer == "The simulated refund was rejected."
    assert db.runs["run-1"].sources == ["fake business data"]


async def test_resume_when_run_does_not_own_the_pause():
    db = FakeRunDB([run(), run("run-2")])
    graph = build_support_graph(StepsWithFakes("refund").steps, InMemorySaver())
    run_actions = actions(graph, db)
    await run_actions.run(job())
    with pytest.raises(RunNotOwnedError):
        await run_actions.resume(
            ResumeAgentJob(run_id="run-2", thread_id="thread-1", decision="approve")
        )
    assert db.runs["run-2"].status == "failed"
    assert db.runs["run-1"].status == "awaiting_approval"


async def test_run_when_thread_has_a_paused_refund():
    db = FakeRunDB([run(), run("run-2")])
    graph = build_support_graph(StepsWithFakes("refund").steps, InMemorySaver())
    run_actions = actions(graph, db)
    await run_actions.run(job())
    with pytest.raises(ValueError, match="awaiting approval"):
        await run_actions.run(job("run-2"))


async def test_run_on_an_old_thread_clears_values_of_the_previous_run():
    db = FakeRunDB([run(), run("run-2")])
    graph = build_support_graph(StepsWithFakes("rag").steps, InMemorySaver())
    run_actions = actions(graph, db)
    await run_actions.run(job())
    await run_actions.run(job("run-2"))
    assert db.runs["run-2"].answer == "Grounded support reply"
    assert db.runs["run-2"].proposed_refund is None


class CancelledGraph:
    async def aget_state(self, config):
        return SimpleNamespace(values={}, tasks=[], next=())

    async def ainvoke(self, graph_input, config):
        raise asyncio.CancelledError


class RedisLostGraph(CancelledGraph):
    async def ainvoke(self, graph_input, config):
        raise RedisConnectionError("redis went away")


@pytest.mark.parametrize(
    "graph, error",
    [(CancelledGraph(), asyncio.CancelledError), (RedisLostGraph(), RedisConnectionError)],
    ids=["worker cancelled", "redis lost"],
)
async def test_run_when_interrupted_stays_recoverable(graph, error):
    db = FakeRunDB([run()])
    with pytest.raises(error):
        await actions(graph, db).run(job())
    assert db.runs["run-1"].status == "running"
    assert db.runs["run-1"].error is None


async def test_recover_finishes_a_decided_pause():
    db = FakeRunDB([run()])
    graph = build_support_graph(StepsWithFakes("refund").steps, InMemorySaver())
    run_actions = actions(graph, db)
    await run_actions.run(job())
    db.decisions["run-1"] = "approve"
    await run_actions.recover(RecoverAgentJob(run_id="run-1"))
    assert db.runs["run-1"].status == "completed"
    assert db.runs["run-1"].answer == "The simulated refund was approved."


async def test_recover_unfinished_skips_threads_a_worker_holds():
    db = FakeRunDB(
        [
            run(),
            run("run-2", "thread-2"),
            run("done", "thread-3").model_copy(update={"status": "completed"}),
        ]
    )
    queue = FakeRunQueue()
    await RunActions(None, db, FakeThreadLock({"thread-2"}), queue).recover_unfinished()
    assert queue.jobs == [RecoverAgentJob(run_id="run-1")]
