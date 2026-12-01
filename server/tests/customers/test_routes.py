import pytest
from fastapi.testclient import TestClient

from customers.customer_actions import CustomerActions
from customers.routes import get_customer_actions
from main import app
from tests.customers.fake_customer_db import FakeCustomerDB
from tests.customers.sample_data import MAYA, SAM, order_row


@pytest.fixture
def db():
    fake = FakeCustomerDB([MAYA, SAM], orders={1: [order_row()]}, in_use={2})
    app.dependency_overrides[get_customer_actions] = lambda: CustomerActions(fake)
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
def client(db):
    return TestClient(app)


def test_identify_customer_route_when_no_match(client):
    response = client.post("/customers/identify", json={"name": "Maya Chen", "email": "x@y.test"})
    assert response.json() == {"customer": None}


def test_list_own_orders_route_when_identity_is_wrong(client):
    response = client.get("/customers/1/orders", params={"name": "Sam Rivera", "email": SAM.email})
    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"


def test_list_own_orders_route(client):
    response = client.get("/customers/1/orders", params={"name": MAYA.name, "email": MAYA.email})
    assert response.json()["orders"][0]["refund_progress"] == "none"


def test_customer_crud_routes(client, db):
    created = client.post("/customers", json={"email": "new@example.test", "name": "New"})
    assert created.status_code == 201
    customer_id = created.json()["id"]
    updated = client.put(
        f"/customers/{customer_id}", json={"email": "new@example.test", "name": "Renamed"}
    )
    assert updated.json()["name"] == "Renamed"
    assert client.delete(f"/customers/{customer_id}").status_code == 204
    assert [customer["id"] for customer in client.get("/customers").json()["customers"]] == [1, 2]


@pytest.mark.parametrize(
    "method, path, body, status, detail",
    [
        (
            "post",
            "/customers",
            {"email": "maya@example.test", "name": "Copy"},
            409,
            "A customer with one of these unique values already exists.",
        ),
        (
            "put",
            "/customers/9",
            {"email": "z@example.test", "name": "Z"},
            404,
            "Customer not found",
        ),
        (
            "delete",
            "/customers/2",
            None,
            409,
            "Cannot delete this row because related records still reference it.",
        ),
    ],
    ids=["duplicate email", "missing customer", "customer with orders"],
)
def test_customer_routes_when_change_is_refused(client, method, path, body, status, detail):
    response = client.request(method, path, json=body)
    assert response.status_code == status
    assert response.json()["detail"] == detail
