from datetime import datetime

import pytest

from runs.logic import (
    daily_run_key,
    message_preview,
    project_action_answer,
    seconds_until_next_utc_day,
    thread_owner,
    thread_problem,
)
from tests.runs.sample_runs import run

OUTCOME = "No simulated refund was applied: order amount changed; start a new review."


@pytest.mark.parametrize(
    "recorded, customer_id, expected",
    [
        (None, None, "no owner"),
        ("anonymous", None, None),
        ("anonymous", 1, "other owner"),
        ("customer:1", 1, None),
        ("customer:1", 2, "other owner"),
    ],
    ids=[
        "legacy thread",
        "anonymous",
        "customer claims anonymous",
        "same customer",
        "other customer",
    ],
)
def test_thread_problem(recorded, customer_id, expected):
    assert thread_problem(recorded, thread_owner(customer_id)) == expected


def test_daily_run_key_uses_the_utc_day():
    assert (
        daily_run_key(datetime.fromisoformat("2025-01-02T23:30:00-05:00"))
        == "daily:runs:2025-01-03"
    )


@pytest.mark.parametrize(
    "now, expected",
    [("2025-01-02T23:59:45+00:00", 15), ("2025-01-02T00:00:00+00:00", 86_400)],
    ids=["seconds before midnight", "at midnight"],
)
def test_seconds_until_next_utc_day(now, expected):
    assert seconds_until_next_utc_day(datetime.fromisoformat(now)) == expected


def test_message_preview_collapses_whitespace_and_cuts_at_200():
    assert message_preview("  a \n b  ") == "a b"
    assert len(message_preview("x" * 500)) == 200


def test_project_action_answer_when_refund_run_completed():
    saved = run(
        status="completed",
        route={"lane": "billing", "handler": "refund", "rationale": "r"},
        answer="Under review; we will update you.",
    )
    projected = project_action_answer(saved, OUTCOME)
    assert projected.answer == OUTCOME
    assert saved.answer == "Under review; we will update you."


def test_project_action_answer_when_run_is_not_a_refund():
    saved = run(
        status="completed",
        route={"lane": "general", "handler": "rag", "rationale": "r"},
        answer="Policy text",
    )
    assert project_action_answer(saved, OUTCOME).answer == "Policy text"


def test_project_action_answer_when_refund_run_still_paused():
    saved = run(
        status="awaiting_approval", route={"lane": "billing", "handler": "refund", "rationale": "r"}
    )
    assert project_action_answer(saved, OUTCOME).answer is None
