import json
from typing import Literal

from runs.models import ChatTurn, Extraction, RunUpdate, SupportState

EXTRACT_PROMPT = (
    "Extract store-support fields. Do not invent an order number or title. "
    "Use only the fixed enum values."
)
ROUTE_PROMPT = (
    "Classify a physical-media support message. Use refund only when the customer explicitly "
    "requests a refund or a damaged/missing item needs a refund review. Use sql only for "
    "aggregate or store-data questions such as sales counts. Use rag for every policy or "
    "order-support question. lane is billing, shipping, returns, or general."
)
SQL_PROMPT = (
    "Write one PostgreSQL SELECT query for the physical-media store. Available tables are "
    "customers(id, email, name), products(id, title, format, sku, price_cents), and "
    "orders(order_number, customer_id, product_id, quantity, ordered_at, status, refund_status). "
    "Never write data. Use current_date for relative dates."
)
RESPOND_PROMPT = (
    "Answer as a concise store support copilot. Use only the supplied evidence and prior thread "
    "context. If a refund was rejected, say so plainly. Never claim a real payment was issued."
)
HISTORY_TURNS = 6


def apply_selected_order(
    extraction: Extraction, customer_id: int | None, selected_order_number: str | None
) -> Extraction:
    """An identified customer's attached order replaces whatever order the model read.

    With no attached order, an identified customer's message names no order, so a guessed
    order number cannot reach another customer's order.
    """
    if customer_id is None:
        return extraction
    return extraction.model_copy(update={"order_number": selected_order_number})


def route_input(state: SupportState) -> str:
    extraction = json.dumps(state.extraction.model_dump() if state.extraction else None)
    return f"Message: {state.message}\nExtraction: {extraction}"


def choose_handler(state: SupportState) -> Literal["rag", "sql", "refund"]:
    if state.handler is None:
        raise ValueError("Handler is missing")
    return state.handler


def respond_input(state: SupportState) -> str:
    history = state.conversation_history[-HISTORY_TURNS:]
    prior_context = (
        "\n".join(f"{turn.role.title()}: {turn.content}" for turn in history[:-1])
        or "No prior messages in this thread."
    )
    route = state.routing.model_dump() if state.routing else None
    return "\n".join(
        [
            f"Prior thread context:\n{prior_context}",
            f"Customer message: {state.message}",
            f"Route: {route}",
            f"Evidence: {state.tool_context or ''}",
        ]
    )


def assistant_turn(answer: str) -> dict:
    return ChatTurn(role="assistant", content=answer).model_dump()


def new_run_input(
    run_id: str, message: str, customer_id: int | None, order_number: str | None
) -> dict:
    """Graph input for a new run on a thread. Every value from the previous run is cleared."""
    return {
        "run_id": run_id,
        "message": message,
        "customer_id": customer_id,
        "selected_order_number": order_number,
        "extraction": None,
        "routing": None,
        "handler": None,
        "tool_context": None,
        "sources": None,
        "proposed_refund": None,
        "decision": None,
        "answer": None,
        "conversation_history": [ChatTurn(role="user", content=message).model_dump()],
    }


def run_update(values: dict, interrupted: dict | None) -> RunUpdate:
    """The run fields to store once the graph stops, from the thread's state values.

    interrupted is what the refund node passed to interrupt(), or None when the graph finished.
    """
    fields = {
        field: values[key]
        for field, key in (
            ("extraction", "extraction"),
            ("route", "routing"),
            ("proposed_refund", "proposed_refund"),
            ("answer", "answer"),
            ("sources", "sources"),
            ("tool_context", "tool_context"),
        )
        if values.get(key) is not None
    }
    if interrupted is not None:
        fields["proposed_refund"] = interrupted.get("proposed_refund")
        return RunUpdate(status="awaiting_approval", **fields)
    return RunUpdate(status="completed", error=None, **fields)


def paused_refund(tasks) -> dict | None:
    """The value the refund node passed to interrupt(), or None when the graph is not paused."""
    for task in tasks:
        if task.interrupts:
            value = task.interrupts[0].value
            return value if isinstance(value, dict) else {}
    return None
