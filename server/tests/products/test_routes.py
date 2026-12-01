import pytest
from fastapi.testclient import TestClient

from main import app
from products.models import Product
from products.product_actions import ProductActions
from products.routes import get_product_actions
from tests.products.fake_product_db import FakeProductDB


@pytest.fixture
def client():
    db = FakeProductDB(
        [Product(id=1, title="Demo disc", format="DVD", sku="DVD-1", price_cents=999)], in_use={1}
    )
    app.dependency_overrides[get_product_actions] = lambda: ProductActions(db)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_product_crud_routes(client):
    body = {"title": "Demo 4K", "format": "4K UHD", "sku": "UHD-2", "price_cents": 2999}
    created = client.post("/products", json=body)
    assert created.status_code == 201
    product_id = created.json()["id"]
    updated = client.put(f"/products/{product_id}", json={**body, "price_cents": 2499})
    assert updated.json()["price_cents"] == 2499
    assert client.delete(f"/products/{product_id}").status_code == 204
    assert [product["id"] for product in client.get("/products").json()["products"]] == [1]


def test_create_product_route_when_format_is_unknown(client):
    body = {"title": "Tape", "format": "VHS", "sku": "VHS-1", "price_cents": 1}
    assert client.post("/products", json=body).status_code == 422


def test_delete_product_route_when_orders_reference_it(client):
    response = client.delete("/products/1")
    assert response.status_code == 409
