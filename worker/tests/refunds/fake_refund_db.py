from refunds.logic import refund_outcome
from refunds.models import LockedOrder
from runs.models import RefundProposal


class FakeRefundDB:
    """The same methods as RefundDB, for one order worth 2999 cents."""

    def __init__(self, amounts: dict[str, int] | None = None):
        self.amounts = amounts if amounts is not None else {"ORD-1001": 2999}
        self.decisions: list[tuple[RefundProposal, bool, str]] = []

    async def order_amount_cents(self, order_number: str) -> int | None:
        return self.amounts.get(order_number)

    async def record_decision(
        self, proposal: RefundProposal, approved: bool, request_id: str
    ) -> str:
        self.decisions.append((proposal, approved, request_id))
        amount = self.amounts.get(proposal.order_number)
        order = (
            None
            if amount is None
            else LockedOrder(refund_status="none", amount_cents=amount, action_exists=False)
        )
        return refund_outcome(order, proposal, approved).message
