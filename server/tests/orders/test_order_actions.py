from datetime import UTC, datetime

import pytest

from orders.errors import DuplicateOrderError, OrderNotFoundError, UnknownOrderReferenceError
from orders.models import OrderInput
from orders.order_actions import OrderActions
from tests.orders.fake_order_db import FakeOrderDB

BODY = OrderInput(
    order_number="ORD-2",
    customer_id=1,
    product_id=1,
    quantity=2,
    ordered_at=datetime(2025, 1, 1, tzinfo=UTC),
    status="processing",
)


async def test_create_order_when_number_is_taken():
    actions = OrderActions(FakeOrderDB())
    await actions.create_order(BODY)
    with pytest.raises(DuplicateOrderError):
        await actions.create_order(BODY)


async def test_create_order_when_customer_does_not_exist():
    with pytest.raises(UnknownOrderReferenceError):
        await OrderActions(FakeOrderDB()).create_order(BODY.model_copy(update={"customer_id": 9}))


async def test_update_order_when_missing():
    with pytest.raises(OrderNotFoundError):
        await OrderActions(FakeOrderDB()).update_order(5, BODY)
