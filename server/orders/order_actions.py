from orders.errors import (
    DuplicateOrderError,
    OrderInUseError,
    OrderNotFoundError,
    UnknownOrderReferenceError,
)
from orders.models import Order, OrderInput, OrderList


# application: one method per thing an employee asks about orders
class OrderActions:
    def __init__(self, db):
        self.db = db

    async def list_orders(self) -> OrderList:
        return OrderList(orders=await self.db.list_orders())

    async def create_order(self, body: OrderInput) -> Order:
        result = await self.db.create_order(body)
        if result == "duplicate":
            raise DuplicateOrderError()
        if result == "unknown_reference":
            raise UnknownOrderReferenceError()
        return result

    async def update_order(self, order_id: int, body: OrderInput) -> Order:
        result = await self.db.update_order(order_id, body)
        if result == "missing":
            raise OrderNotFoundError()
        if result == "duplicate":
            raise DuplicateOrderError()
        if result == "unknown_reference":
            raise UnknownOrderReferenceError()
        if result == "in_use":
            raise OrderInUseError()
        return result

    async def delete_order(self, order_id: int) -> None:
        result = await self.db.delete_order(order_id)
        if result == "missing":
            raise OrderNotFoundError()
        if result == "in_use":
            raise OrderInUseError()
