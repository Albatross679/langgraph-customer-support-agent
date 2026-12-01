from customers.errors import CustomerInUseError, CustomerNotFoundError, DuplicateCustomerError
from customers.logic import customer_order
from customers.models import (
    Customer,
    CustomerIdentity,
    CustomerInput,
    CustomerList,
    CustomerOrderList,
)


# application: one method per thing a user asks about customers
class CustomerActions:
    def __init__(self, db):
        self.db = db

    async def list_customers(self) -> CustomerList:
        return CustomerList(customers=await self.db.list_customers())

    async def create_customer(self, body: CustomerInput) -> Customer:
        customer = await self.db.create_customer(body)
        if customer is None:
            raise DuplicateCustomerError()
        return customer

    async def update_customer(self, customer_id: int, body: CustomerInput) -> Customer:
        result = await self.db.update_customer(customer_id, body)
        if result == "missing":
            raise CustomerNotFoundError()
        if result == "duplicate":
            raise DuplicateCustomerError()
        return result

    async def delete_customer(self, customer_id: int) -> None:
        result = await self.db.delete_customer(customer_id)
        if result == "missing":
            raise CustomerNotFoundError()
        if result == "in_use":
            raise CustomerInUseError()

    async def identify_customer(self, name: str, email: str) -> CustomerIdentity | None:
        return await self.db.identify_customer(name, email)

    async def require_customer(self, customer_id: int, name: str, email: str) -> CustomerIdentity:
        """Check that the name and email belong to this customer id. This is not authentication."""
        customer = await self.db.identify_customer(name, email)
        if customer is None or customer.id != customer_id:
            raise CustomerNotFoundError()
        return customer

    async def customer_owns_order(self, customer_id: int, order_number: str) -> bool:
        return await self.db.customer_owns_order(customer_id, order_number)

    async def list_own_orders(self, customer_id: int, name: str, email: str) -> CustomerOrderList:
        await self.require_customer(customer_id, name, email)
        rows = await self.db.customer_orders(customer_id)
        return CustomerOrderList(orders=[customer_order(row) for row in rows])
