import asyncio
import uuid

import pytest

from refunds.errors import DecisionMismatchError
from refunds.logic import ALREADY_APPROVED, APPROVED, MISSING_ORDER
from refunds.refund_actions import RefundActions
from refunds.refund_db import RefundDB
from runs.models import RefundProposal


async def scalar(pool, sql, *params):
    async with pool.connection() as conn:
        result = await conn.execute(sql, params)
        return (await result.fetchone())[0]


async def test_record_decision_when_many_approvals_race(test_pool):
    actions = RefundActions(RefundDB(test_pool))
    proposal = await actions.propose("ORD-1001", "test")
    request_ids = [str(uuid.uuid4()) for _ in range(8)]
    outcomes = await asyncio.gather(
        *[actions.decide(proposal, True, request_id) for request_id in request_ids]
    )
    assert outcomes.count(APPROVED) == 1
    assert outcomes.count(ALREADY_APPROVED) == 7
    assert await scalar(test_pool, "SELECT count(*) FROM refund_actions") == 1
    # A repeat of a request returns its first outcome. A different decision is refused.
    assert await actions.decide(proposal, True, request_ids[0]) == outcomes[0]
    with pytest.raises(DecisionMismatchError):
        await actions.decide(proposal, False, request_ids[0])


async def test_record_decision_when_employee_cleared_an_approved_status(test_pool):
    actions = RefundActions(RefundDB(test_pool))
    proposal = await actions.propose("ORD-1001", "test")
    await actions.decide(proposal, True, "first")
    async with test_pool.connection() as conn:
        await conn.execute(
            "UPDATE orders SET refund_status = 'none' WHERE order_number = 'ORD-1001'"
        )
    assert await actions.decide(proposal, False, "second") == ALREADY_APPROVED
    assert (
        await scalar(test_pool, "SELECT refund_status FROM orders WHERE order_number = 'ORD-1001'")
        == "approved"
    )


async def test_record_decision_when_order_does_not_exist(test_pool):
    proposal = RefundProposal(order_number="ORD-404", amount_cents=0, reason="test")
    assert await RefundDB(test_pool).record_decision(proposal, True, "r") == MISSING_ORDER
    assert await scalar(
        test_pool, "SELECT outcome FROM refund_decisions WHERE request_id = 'r'"
    ) == (MISSING_ORDER)


async def test_propose_fixes_quantity_times_price(test_pool):
    proposal = await RefundActions(RefundDB(test_pool)).propose("ORD-1005", "damaged_disc")
    assert proposal.amount_cents == 3 * 2999
