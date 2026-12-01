import pytest

from customers.customer_actions import CustomerActions
from customers.errors import CustomerInUseError, CustomerNotFoundError, DuplicateCustomerError
from customers.models import CustomerInput
from tests.customers.fake_customer_db import FakeCustomerDB
from tests.customers.sample_data import MAYA, SAM, order_row


def actions(**kwargs) -> CustomerActions:
    return CustomerActions(FakeCustomerDB([MAYA, SAM], **kwargs))


async def test_require_customer_when_identity_matches():
    customer = await actions().require_customer(1, "Maya Chen", "maya@example.test")
    assert customer.id == 1


@pytest.mark.parametrize(
    "customer_id, name, email",
    [(1, "Maya Chen", "wrong@example.test"), (2, "Maya Chen", "maya@example.test")],
    ids=["wrong email", "another customer's identity"],
)
async def test_require_customer_when_identity_does_not_match(customer_id, name, email):
    with pytest.raises(CustomerNotFoundError):
        await actions().require_customer(customer_id, name, email)


async def test_list_own_orders_when_a_run_is_paused():
    result = await actions(orders={1: [order_row(awaiting_approval=True)]}).list_own_orders(
        1, "Maya Chen", "maya@example.test"
    )
    assert [order.refund_progress for order in result.orders] == ["awaiting_approval"]


async def test_list_own_orders_when_identity_is_wrong():
    with pytest.raises(CustomerNotFoundError):
        await actions().list_own_orders(1, "Maya Chen", "sam@example.test")


async def test_create_customer_when_email_is_taken():
    with pytest.raises(DuplicateCustomerError):
        await actions().create_customer(CustomerInput(email=SAM.email, name="Other"))


async def test_update_customer_when_missing():
    with pytest.raises(CustomerNotFoundError):
        await actions().update_customer(9, CustomerInput(email="new@example.test", name="New"))


async def test_delete_customer_when_orders_reference_it():
    db = FakeCustomerDB([MAYA], in_use={1})
    with pytest.raises(CustomerInUseError):
        await CustomerActions(db).delete_customer(1)
    assert 1 in db.customers
