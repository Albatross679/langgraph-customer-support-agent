import pytest

from customers.errors import CustomerNotFoundError
from runs.errors import (
    DailyLimitReachedError,
    DecisionConflictError,
    OrderNeedsCustomerError,
    OrderNotOwnedError,
    RunNotFoundError,
    ThreadOwnerMismatchError,
    ThreadOwnerMissingError,
)
from runs.models import DecisionRequest, ResumeAgentJob, RunAgentJob, RunRequest
from tests.customers.sample_data import MAYA_IDENTITY, SAM_IDENTITY
from tests.runs.sample_runs import PROPOSAL, RunActionsWithFakes, run


async def test_create_run_stores_the_run_then_queues_it():
    fakes = RunActionsWithFakes()
    created = await fakes.actions.create_run(RunRequest(message="  Where is\n my order? "))
    stored = fakes.db.runs[created.run_id]
    assert stored.status == "queued"
    assert stored.message_preview == "Where is my order?"
    assert fakes.db.thread_owners[created.thread_id] == "anonymous"
    assert fakes.queue.jobs == [
        RunAgentJob(
            run_id=created.run_id, thread_id=created.thread_id, message="  Where is\n my order? "
        )
    ]


async def test_create_run_when_daily_limit_is_reached():
    fakes = RunActionsWithFakes(daily_run_limit=1)
    await fakes.actions.create_run(RunRequest(message="First"))
    with pytest.raises(DailyLimitReachedError):
        await fakes.actions.create_run(RunRequest(message="Second"))
    assert len(fakes.queue.jobs) == 1


async def test_create_run_when_daily_limit_is_zero():
    fakes = RunActionsWithFakes(daily_run_limit=0)
    for _ in range(3):
        await fakes.actions.create_run(RunRequest(message="Unlimited"))
    assert fakes.counter.counts == {}


async def test_create_run_when_employee_lowers_the_limit():
    fakes = RunActionsWithFakes(daily_run_limit=50)
    fakes.limit_db.limit = 1
    await fakes.actions.create_run(RunRequest(message="First"))
    with pytest.raises(DailyLimitReachedError):
        await fakes.actions.create_run(RunRequest(message="Second"))


async def test_create_run_when_customer_continues_another_customers_thread():
    fakes = RunActionsWithFakes()
    first = await fakes.actions.create_run(RunRequest(message="Mine", customer=MAYA_IDENTITY))
    with pytest.raises(ThreadOwnerMismatchError):
        await fakes.actions.create_run(
            RunRequest(message="Not mine", thread_id=first.thread_id, customer=SAM_IDENTITY)
        )
    # A refused follow-up uses none of the daily budget.
    assert sum(fakes.counter.counts.values()) == 1


async def test_create_run_when_customer_claims_an_anonymous_thread():
    fakes = RunActionsWithFakes()
    first = await fakes.actions.create_run(RunRequest(message="Anonymous"))
    with pytest.raises(ThreadOwnerMismatchError):
        await fakes.actions.create_run(
            RunRequest(message="Mine now", thread_id=first.thread_id, customer=MAYA_IDENTITY)
        )


async def test_create_run_when_thread_has_no_recorded_owner():
    fakes = RunActionsWithFakes()
    with pytest.raises(ThreadOwnerMissingError):
        await fakes.actions.create_run(RunRequest(message="Old", thread_id="legacy-thread"))
    assert fakes.counter.counts == {}


async def test_create_run_when_same_customer_follows_up():
    fakes = RunActionsWithFakes()
    first = await fakes.actions.create_run(RunRequest(message="Mine", customer=MAYA_IDENTITY))
    second = await fakes.actions.create_run(
        RunRequest(message="More", thread_id=first.thread_id, customer=MAYA_IDENTITY)
    )
    assert second.thread_id == first.thread_id


@pytest.mark.parametrize(
    "request_body, error",
    [
        (
            RunRequest(message="Help", customer=MAYA_IDENTITY, order_number="ORD-9999"),
            OrderNotOwnedError,
        ),
        (RunRequest(message="Help", order_number="ORD-1001"), OrderNeedsCustomerError),
        (
            RunRequest(
                message="Help", customer=MAYA_IDENTITY.model_copy(update={"email": "x@y.test"})
            ),
            CustomerNotFoundError,
        ),
    ],
    ids=["order of another account", "order without identity", "wrong identity"],
)
async def test_create_run_when_customer_details_are_refused(request_body, error):
    fakes = RunActionsWithFakes()
    with pytest.raises(error):
        await fakes.actions.create_run(request_body)
    assert fakes.queue.jobs == []


async def test_create_run_with_an_order_of_the_customer():
    fakes = RunActionsWithFakes()
    created = await fakes.actions.create_run(
        RunRequest(message="Scratched", customer=MAYA_IDENTITY, order_number="ORD-1001")
    )
    assert fakes.db.runs[created.run_id].customer_id == 1
    assert fakes.queue.jobs[0].order_number == "ORD-1001"


async def test_get_customer_run_when_run_belongs_to_another_customer():
    fakes = RunActionsWithFakes([run(customer_id=2)])
    with pytest.raises(RunNotFoundError):
        await fakes.actions.get_customer_run(1, MAYA_IDENTITY.name, MAYA_IDENTITY.email, "run-1")


async def test_get_customer_run():
    fakes = RunActionsWithFakes([run(customer_id=1)])
    found = await fakes.actions.get_customer_run(
        1, MAYA_IDENTITY.name, MAYA_IDENTITY.email, "run-1"
    )
    assert found.run_id == "run-1"


async def test_decide_run_queues_a_resume():
    fakes = RunActionsWithFakes([run(status="awaiting_approval", proposed_refund=PROPOSAL)])
    await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    assert fakes.queue.jobs == [
        ResumeAgentJob(run_id="run-1", thread_id="thread-1", decision="approve")
    ]


async def test_decide_run_when_a_different_decision_exists():
    fakes = RunActionsWithFakes([run(status="awaiting_approval")])
    await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    with pytest.raises(DecisionConflictError):
        await fakes.actions.decide_run("run-1", DecisionRequest(decision="reject"))


async def test_decide_run_when_completed_run_replays_its_decision():
    fakes = RunActionsWithFakes([run(status="awaiting_approval")])
    await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    fakes.db.runs["run-1"] = run(status="completed")
    await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    assert len(fakes.queue.jobs) == 1


async def test_decide_run_when_run_is_not_paused():
    fakes = RunActionsWithFakes([run(status="running")])
    with pytest.raises(DecisionConflictError):
        await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))


async def test_decide_run_when_queue_fails_leaves_the_decision_retryable():
    fakes = RunActionsWithFakes([run(status="awaiting_approval")])
    fakes.queue.error = RuntimeError("queue unavailable")
    with pytest.raises(RuntimeError, match="queue unavailable"):
        await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    fakes.queue.error = None
    await fakes.actions.decide_run("run-1", DecisionRequest(decision="approve"))
    assert fakes.db.runs["run-1"].status == "awaiting_approval"
    assert len(fakes.queue.jobs) == 1


async def test_list_runs_when_filtered_and_paged():
    fakes = RunActionsWithFakes(
        [
            run(run_id="old", status="completed", created_at="2025-01-01T00:00:00Z"),
            run(run_id="new", status="completed", created_at="2025-01-02T00:00:00Z"),
            run(run_id="paused", status="awaiting_approval", created_at="2025-01-03T00:00:00Z"),
        ]
    )
    page = await fakes.actions.list_runs("completed", limit=1, offset=0)
    assert [item.run_id for item in page.runs] == ["new"]
    assert page.total == 2
