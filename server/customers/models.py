from typing import Literal

from pydantic import BaseModel, Field

type RefundProgress = Literal["none", "awaiting_approval", "approved", "rejected"]


class CustomerInput(BaseModel):
    email: str = Field(min_length=3, max_length=320, description="Unique customer email address")
    name: str = Field(min_length=1, max_length=200, description="Customer display name")


class Customer(CustomerInput):
    id: int = Field(description="Customer id")


class CustomerList(BaseModel):
    customers: list[Customer] = Field(description="Every customer, ordered by id")


class CustomerIdentity(BaseModel):
    id: int = Field(description="Customer id")
    name: str = Field(description="Customer name exactly as stored")
    email: str = Field(description="Customer email exactly as stored")


class CustomerIdentificationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255, description="Name the customer typed")
    email: str = Field(min_length=1, max_length=320, description="Email the customer typed")


class CustomerIdentificationResponse(BaseModel):
    customer: CustomerIdentity | None = Field(
        default=None, description="The matching customer, or null when name and email match none"
    )


class CustomerOrderRow(BaseModel):
    """One of a customer's orders as stored, before refund progress is worked out."""

    order_number: str = Field(description="Store order number")
    title: str = Field(description="Product title")
    media_format: str = Field(description="Blu-ray, DVD, 4K UHD, or box set")
    quantity: int = Field(description="Units ordered")
    ordered_at: str = Field(description="When the order was placed, as PostgreSQL text")
    status: str = Field(description="Fulfilment status, such as delivered or shipped")
    refund_status: Literal["none", "approved", "rejected"] = Field(
        description="Refund decision stored on the order"
    )
    awaiting_approval: bool = Field(
        description="Whether one of this customer's runs is paused on a refund for this order"
    )


class CustomerOrder(BaseModel):
    order_number: str = Field(description="Store order number")
    title: str = Field(description="Product title")
    media_format: str = Field(description="Blu-ray, DVD, 4K UHD, or box set")
    quantity: int = Field(description="Units ordered")
    ordered_at: str = Field(description="When the order was placed, as PostgreSQL text")
    status: str = Field(description="Fulfilment status, such as delivered or shipped")
    refund_progress: RefundProgress = Field(description="Where the order's refund stands")


class CustomerOrderList(BaseModel):
    orders: list[CustomerOrder] = Field(description="The customer's orders, newest first")
