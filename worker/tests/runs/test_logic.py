from types import SimpleNamespace

import pytest

from runs.logic import (
    apply_selected_order,
    choose_handler,
    new_run_input,
    paused_refund,
    respond_input,
    run_update,
)
from runs.models import Extraction, SupportState

EXTRACTION = Extraction(order_number="ORD-1001", issue_type="refund")


@pytest.mark.parametrize(
    "customer_id, selected, expected",
    [(None, None, "ORD-1001"), (1, "ORD-1004", "ORD-1004"), (1, None, None)],
    ids=["anonymous keeps model order", "attached order wins", "customer without attached order"],
)
def test_apply_selected_order(customer_id, selected, expected):
    assert apply_selected_order(EXTRACTION, customer_id, selected).order_number == expected


def test_choose_handler_when_route_is_missing():
    with pytest.raises(ValueError, match="Handler is missing"):
        choose_handler(SupportState(run_id="r", message="m"))


def test_respond_input_includes_the_last_messages_of_the_thread():
    state = SupportState(
        run_id="r",
        message="What did I ask?",
        tool_context="Evidence text",
        conversation_history=[
            {"role": "user", "content": f"Message {index}"} for index in range(8)
        ],
    )
    text = respond_input(state)
    assert "User: Message 2" in text
    assert "User: Message 1\n" not in text
    assert "Message 7" not in text.split("Customer message")[0]
    assert text.endswith("Evidence: Evidence text")


def test_respond_input_when_thread_is_new():
    text = respond_input(SupportState(run_id="r", message="Hi", conversation_history=[]))
    assert "No prior messages in this thread." in text


def test_new_run_input_clears_the_previous_run():
    graph_input = new_run_input("run-2", "new question", None, None)
    assert graph_input["answer"] is None
    assert graph_input["proposed_refund"] is None
    assert graph_input["conversation_history"] == [{"role": "user", "content": "new question"}]


def test_run_update_when_graph_finished():
    update = run_update(
        {"answer": "Done", "routing": {"lane": "general", "handler": "rag", "rationale": "r"}}, None
    )
    assert update.model_dump(exclude_unset=True, mode="json") == {
        "status": "completed",
        "error": None,
        "answer": "Done",
        "route": {"lane": "general", "handler": "rag", "rationale": "r"},
    }


def test_run_update_when_graph_paused_on_a_refund():
    proposal = {"order_number": "ORD-1", "amount_cents": 5, "currency": "USD", "reason": "x"}
    update = run_update({}, {"proposed_refund": proposal})
    assert update.status == "awaiting_approval"
    assert "error" not in update.model_fields_set
    assert update.proposed_refund.amount_cents == 5


def test_paused_refund():
    paused = SimpleNamespace(interrupts=[SimpleNamespace(value={"proposed_refund": {}})])
    assert paused_refund([SimpleNamespace(interrupts=[]), paused]) == {"proposed_refund": {}}
    assert paused_refund([]) is None
