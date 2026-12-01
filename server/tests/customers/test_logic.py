import pytest

from customers.logic import refund_progress
from tests.customers.sample_data import order_row

CASES = [
    {"name": "no refund", "row": {}, "expected": "none"},
    {"name": "paused run", "row": {"awaiting_approval": True}, "expected": "awaiting_approval"},
    {"name": "rejected", "row": {"refund_status": "rejected"}, "expected": "rejected"},
    {
        "name": "rejected then paused again",
        "row": {"refund_status": "rejected", "awaiting_approval": True},
        "expected": "awaiting_approval",
    },
    {
        "name": "approved stays approved while another run is paused",
        "row": {"refund_status": "approved", "awaiting_approval": True},
        "expected": "approved",
    },
]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_refund_progress(case):
    assert refund_progress(order_row(**case["row"])) == case["expected"]
