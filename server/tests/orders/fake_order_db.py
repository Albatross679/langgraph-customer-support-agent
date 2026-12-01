from orders.models import Order, OrderInput


class FakeOrderDB:
    """The same methods as OrderDB, on a dict. Customer and product ids 1 and 2 exist."""

    KNOWN_IDS = {1, 2}

    def __init__(self, orders: list[Order] | None = None):
        self.orders = {order.id: order for order in orders or []}

    async def list_orders(self) -> list[Order]:
        return sorted(self.orders.values(), key=lambda order: order.id)

    async def create_order(self, body: OrderInput):
        problem = self._problem(body, None)
        if problem:
            return problem
        order = Order(id=max(self.orders, default=0) + 1, **body.model_dump())
        self.orders[order.id] = order
        return order

    async def update_order(self, order_id: int, body: OrderInput):
        if order_id not in self.orders:
            return "missing"
        problem = self._problem(body, order_id)
        if problem:
            return problem
        self.orders[order_id] = Order(id=order_id, **body.model_dump())
        return self.orders[order_id]

    async def delete_order(self, order_id: int):
        if self.orders.pop(order_id, None) is None:
            return "missing"
        return "deleted"

    def _problem(self, body: OrderInput, order_id: int | None) -> str | None:
        if any(
            o.order_number == body.order_number and o.id != order_id for o in self.orders.values()
        ):
            return "duplicate"
        if body.customer_id not in self.KNOWN_IDS or body.product_id not in self.KNOWN_IDS:
            return "unknown_reference"
        return None
