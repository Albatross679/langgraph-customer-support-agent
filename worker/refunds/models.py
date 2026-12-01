from typing import Literal

from pydantic import BaseModel, Field


class LockedOrder(BaseModel):
    """An order row read under FOR UPDATE, with whether the refund ledger already holds it."""

    refund_status: Literal["none", "approved", "rejected"] = Field(
        description="Refund decision stored on the order"
    )
    amount_cents: int = Field(description="Quantity times unit price, in US cents")
    action_exists: bool = Field(description="Whether refund_actions has a row for this order")


class RecordedDecision(BaseModel):
    order_number: str = Field(description="Order the decision was about")
    approved: bool = Field(description="Whether the refund was approved")
    outcome: str = Field(description="Outcome text shown to the customer")


class RefundOutcome(BaseModel):
    kind: Literal["order_missing", "already_approved", "amount_changed", "approved", "rejected"] = (
        Field(description="What happened to the order")
    )
    message: str = Field(description="Outcome text shown to the customer")
