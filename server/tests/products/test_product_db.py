from products.models import ProductInput
from products.product_db import ProductDB


async def test_product_crud(test_pool):
    db = ProductDB(test_pool)
    body = ProductInput(title="New", format="4K UHD", sku="NEW-4K", price_cents=1000)
    created = await db.create_product(body)
    assert await db.create_product(body) is None
    edited = body.model_copy(update={"price_cents": 900})
    assert (await db.update_product(created.id, edited)).price_cents == 900
    assert await db.update_product(created.id, body.model_copy(update={"sku": "TLH-4K"})) == (
        "duplicate"
    )
    assert await db.delete_product(created.id) == "deleted"
    assert await db.delete_product(created.id) == "missing"


async def test_delete_product_when_orders_reference_it(test_pool):
    assert await ProductDB(test_pool).delete_product(1) == "in_use"
