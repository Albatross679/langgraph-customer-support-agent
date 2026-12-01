import pytest

from refunds.logic import missing_order_proposal, refund_outcome
from refunds.models import LockedOrder
from runs.models import RefundProposal

PROPOSAL = RefundProposal(order_number="ORD-1001", amount_cents=2999, reason="damaged_disc")


def order(**changes) -> LockedOrder:
    return LockedOrder(
        **{"refund_status": "none", "amount_cents": 2999, "action_exists": False, **changes}
    )


CASES = [
    {"name": "missing order", "order": None, "approved": True, "kind": "order_missing"},
    {"name": "approve", "order": order(), "approved": True, "kind": "approved"},
    {"name": "reject", "order": order(), "approved": False, "kind": "rejected"},
    {
        "name": "approve after rejection",
        "order": order(refund_status="rejected"),
        "approved": True,
        "kind": "approved",
    },
    {
        "name": "already approved",
        "order": order(refund_status="approved"),
        "approved": False,
        "kind": "already_approved",
    },
    {
        "name": "ledger approved but status cleared",
        "order": order(action_exists=True),
        "approved": True,
        "kind": "already_approved",
    },
    {
        "name": "amount changed",
        "order": order(amount_cents=5998),
        "approved": True,
        "kind": "amount_changed",
    },
]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_refund_outcome(case):
    assert refund_outcome(case["order"], PROPOSAL, case["approved"]).kind == case["kind"]


@pytest.mark.parametrize(
    "order_number, expected",
    [
        (None, ("unknown", "refund; order number required")),
        ("ORD-X", ("ORD-X", "refund; order not found")),
    ],
    ids=["no order number", "unknown order"],
)
def test_missing_order_proposal(order_number, expected):
    proposal = missing_order_proposal(order_number, "refund")
    assert (proposal.order_number, proposal.reason) == expected
    assert proposal.amount_cents == 0
