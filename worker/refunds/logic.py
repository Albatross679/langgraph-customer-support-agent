from refunds.models import LockedOrder, RefundOutcome
from runs.models import RefundProposal

MISSING_ORDER = "No simulated refund was applied: order not found; an order number is required."
ALREADY_APPROVED = (
    "The order already has an approved simulated refund. No additional action was applied."
)
AMOUNT_CHANGED = "No simulated refund was applied: order amount changed; start a new review."
APPROVED = "The simulated refund was approved."
REJECTED = "The simulated refund was rejected."


def missing_order_proposal(order_number: str | None, reason: str) -> RefundProposal:
    if not order_number:
        return RefundProposal(
            order_number="unknown", amount_cents=0, reason=f"{reason}; order number required"
        )
    return RefundProposal(
        order_number=order_number, amount_cents=0, reason=f"{reason}; order not found"
    )


def refund_outcome(
    order: LockedOrder | None, proposal: RefundProposal, approved: bool
) -> RefundOutcome:
    """Decide what a human decision does to an order. The ledger, not the order row, is final."""
    if order is None:
        return RefundOutcome(kind="order_missing", message=MISSING_ORDER)
    if order.refund_status == "approved" or order.action_exists:
        return RefundOutcome(kind="already_approved", message=ALREADY_APPROVED)
    # The proposal fixed the amount before the pause. A changed order needs a new review.
    if order.amount_cents != proposal.amount_cents:
        return RefundOutcome(kind="amount_changed", message=AMOUNT_CHANGED)
    if approved:
        return RefundOutcome(kind="approved", message=APPROVED)
    return RefundOutcome(kind="rejected", message=REJECTED)
