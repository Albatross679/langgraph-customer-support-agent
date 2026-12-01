import pytest
from fastapi.testclient import TestClient

from main import app
from orders.order_actions import OrderActions
from orders.routes import get_order_actions
from tests.orders.fake_order_db import FakeOrderDB

BODY = {
    "order_number": "ORD-2",
    "customer_id": 1,
    "product_id": 1,
    "quantity": 2,
    "ordered_at": "2025-01-01T12:00:00Z",
    "status": "processing",
}


@pytest.fixture
def client():
    actions = OrderActions(FakeOrderDB())
    app.dependency_overrides[get_order_actions] = lambda: actions
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_order_crud_routes(client):
    created = client.post("/orders", json=BODY)
    assert created.status_code == 201
    assert created.json()["refund_status"] == "none"
    order_id = created.json()["id"]
    updated = client.put(f"/orders/{order_id}", json={**BODY, "status": "shipped"})
    assert updated.json()["status"] == "shipped"
    assert client.delete(f"/orders/{order_id}").status_code == 204
    assert client.get("/orders").json() == {"orders": []}


def test_create_order_route_when_product_does_not_exist(client):
    response = client.post("/orders", json={**BODY, "product_id": 9})
    assert response.status_code == 409
    assert response.json()["detail"] == "The customer or product for this order does not exist."
