from customers.customer_db import CustomerDB
from customers.models import CustomerInput


async def test_create_customer_when_email_is_taken(test_pool):
    db = CustomerDB(test_pool)
    assert await db.create_customer(CustomerInput(email="maya@example.test", name="X")) is None


async def test_create_update_and_delete_customer(test_pool):
    db = CustomerDB(test_pool)
    created = await db.create_customer(CustomerInput(email="new@example.test", name="New"))
    updated = await db.update_customer(
        created.id, CustomerInput(email="new@example.test", name="Renamed")
    )
    assert updated.name == "Renamed"
    assert await db.delete_customer(created.id) == "deleted"
    assert await db.delete_customer(created.id) == "missing"


async def test_update_customer_when_email_belongs_to_another(test_pool):
    db = CustomerDB(test_pool)
    assert (
        await db.update_customer(1, CustomerInput(email="sam@example.test", name="Maya"))
        == "duplicate"
    )
    assert (
        await db.update_customer(999, CustomerInput(email="z@example.test", name="Z")) == "missing"
    )


async def test_delete_customer_when_orders_reference_it(test_pool):
    assert await CustomerDB(test_pool).delete_customer(1) == "in_use"


async def test_identify_customer_needs_exact_name_and_email(test_pool):
    db = CustomerDB(test_pool)
    assert (await db.identify_customer("Maya Chen", "maya@example.test")).id == 1
    assert await db.identify_customer("maya chen", "maya@example.test") is None


async def test_customer_orders_when_a_run_is_paused_on_one(test_pool):
    async with test_pool.connection() as conn:
        await conn.execute(
            """INSERT INTO support_runs (run_id, payload) VALUES
               ('paused', '{"run_id": "paused", "thread_id": "t", "status": "awaiting_approval",
                            "customer_id": 1, "order_number": "ORD-1004"}'),
               ('other-customer', '{"run_id": "other-customer", "thread_id": "u",
                                    "status": "awaiting_approval", "customer_id": 2,
                                    "order_number": "ORD-1001"}')"""
        )
    rows = await CustomerDB(test_pool).customer_orders(1)
    assert [(row.order_number, row.awaiting_approval) for row in rows] == [
        ("ORD-1001", False),
        ("ORD-1004", True),
    ]
    assert await CustomerDB(test_pool).customer_owns_order(1, "ORD-1004")
    assert not await CustomerDB(test_pool).customer_owns_order(1, "ORD-1002")
