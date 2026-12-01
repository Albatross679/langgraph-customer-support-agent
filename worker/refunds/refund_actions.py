from refunds.logic import missing_order_proposal
from runs.models import RefundProposal


# application: proposing a refund and recording the human decision on it
class RefundActions:
    def __init__(self, db):
        self.db = db

    async def propose(self, order_number: str | None, reason: str) -> RefundProposal:
        """Fix the amount now. The decision later checks the order still has this amount."""
        amount = await self.db.order_amount_cents(order_number) if order_number else None
        if amount is None:
            return missing_order_proposal(order_number, reason)
        return RefundProposal(order_number=order_number, amount_cents=amount, reason=reason)

    async def decide(self, proposal: RefundProposal, approved: bool, request_id: str) -> str:
        return await self.db.record_decision(proposal, approved, request_id)
