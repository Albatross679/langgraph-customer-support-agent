from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class OrderInput(BaseModel):
    order_number: str = Field(min_length=1, max_length=100, description="Unique store order number")
    customer_id: int = Field(gt=0, description="Id of the customer who placed the order")
    product_id: int = Field(gt=0, description="Id of the ordered product")
    quantity: int = Field(gt=0, description="Units ordered")
    ordered_at: datetime = Field(description="When the order was placed")
    status: str = Field(
        min_length=1, max_length=50, description="Fulfilment status, such as delivered"
    )
    refund_status: Literal["none", "approved", "rejected"] = Field(
        default="none", description="Refund decision stored on the order"
    )


class Order(OrderInput):
    id: int = Field(description="Order id")


class OrderList(BaseModel):
    orders: list[Order] = Field(description="Every order, ordered by id")
