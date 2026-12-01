from datetime import UTC, datetime

from orders.models import OrderInput
from orders.order_db import OrderDB

BODY = OrderInput(
    order_number="ORD-9001",
    customer_id=1,
    product_id=1,
    quantity=1,
    ordered_at=datetime(2025, 1, 1, tzinfo=UTC),
    status="delivered",
)


async def test_order_crud(test_pool):
    db = OrderDB(test_pool)
    created = await db.create_order(BODY)
    assert created.ordered_at == BODY.ordered_at
    assert await db.create_order(BODY) == "duplicate"
    updated = await db.update_order(created.id, BODY.model_copy(update={"status": "shipped"}))
    assert updated.status == "shipped"
    assert await db.delete_order(created.id) == "deleted"
    assert await db.delete_order(created.id) == "missing"


async def test_create_order_when_product_does_not_exist(test_pool):
    body = BODY.model_copy(update={"product_id": 999})
    assert await OrderDB(test_pool).create_order(body) == "unknown_reference"


async def test_change_order_when_the_refund_ledger_references_it(test_pool):
    async with test_pool.connection() as conn:
        await conn.execute(
            "INSERT INTO refund_actions (order_number, request_id, amount_cents) "
            "VALUES ('ORD-1001', 'run-1', 2999)"
        )
    db = OrderDB(test_pool)
    order = next(order for order in await db.list_orders() if order.order_number == "ORD-1001")
    renamed = OrderInput(**order.model_dump(exclude={"id"})).model_copy(
        update={"order_number": "ORD-RENAMED"}
    )
    assert await db.update_order(order.id, renamed) == "in_use"
    assert await db.delete_order(order.id) == "in_use"
