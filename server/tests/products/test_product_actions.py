import pytest

from products.errors import DuplicateProductError, ProductInUseError, ProductNotFoundError
from products.models import Product, ProductInput
from products.product_actions import ProductActions
from tests.products.fake_product_db import FakeProductDB

DISC = Product(id=1, title="Demo disc", format="DVD", sku="DVD-1", price_cents=999)


async def test_update_product():
    db = FakeProductDB([DISC])
    body = ProductInput(title="Edited", format="DVD", sku="DVD-1", price_cents=899)
    assert (await ProductActions(db).update_product(1, body)).title == "Edited"


async def test_create_product_when_sku_is_taken():
    body = ProductInput(title="Copy", format="DVD", sku="DVD-1", price_cents=1)
    with pytest.raises(DuplicateProductError):
        await ProductActions(FakeProductDB([DISC])).create_product(body)


async def test_delete_product_when_missing():
    with pytest.raises(ProductNotFoundError):
        await ProductActions(FakeProductDB()).delete_product(1)


async def test_delete_product_when_orders_reference_it():
    with pytest.raises(ProductInUseError):
        await ProductActions(FakeProductDB([DISC], in_use={1})).delete_product(1)
