from customers.models import Customer, CustomerIdentity, CustomerInput, CustomerOrderRow


class FakeCustomerDB:
    """The same methods as CustomerDB, on dicts."""

    def __init__(
        self,
        customers: list[Customer] | None = None,
        orders: dict[int, list[CustomerOrderRow]] | None = None,
        in_use: set[int] | None = None,
    ):
        self.customers = {customer.id: customer for customer in customers or []}
        self.orders = orders or {}
        self.in_use = in_use or set()

    async def list_customers(self) -> list[Customer]:
        return sorted(self.customers.values(), key=lambda customer: customer.id)

    async def create_customer(self, body: CustomerInput) -> Customer | None:
        if any(customer.email == body.email for customer in self.customers.values()):
            return None
        customer = Customer(id=max(self.customers, default=0) + 1, **body.model_dump())
        self.customers[customer.id] = customer
        return customer

    async def update_customer(self, customer_id: int, body: CustomerInput):
        if customer_id not in self.customers:
            return "missing"
        if any(
            customer.email == body.email and customer.id != customer_id
            for customer in self.customers.values()
        ):
            return "duplicate"
        self.customers[customer_id] = Customer(id=customer_id, **body.model_dump())
        return self.customers[customer_id]

    async def delete_customer(self, customer_id: int):
        if customer_id not in self.customers:
            return "missing"
        if customer_id in self.in_use:
            return "in_use"
        del self.customers[customer_id]
        return "deleted"

    async def identify_customer(self, name: str, email: str) -> CustomerIdentity | None:
        for customer in self.customers.values():
            if (customer.name, customer.email) == (name, email):
                return CustomerIdentity(id=customer.id, name=customer.name, email=customer.email)
        return None

    async def customer_owns_order(self, customer_id: int, order_number: str) -> bool:
        return any(row.order_number == order_number for row in self.orders.get(customer_id, []))

    async def customer_orders(self, customer_id: int) -> list[CustomerOrderRow]:
        return self.orders.get(customer_id, [])
