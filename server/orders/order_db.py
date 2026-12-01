from typing import Literal

from psycopg import errors
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from orders.models import Order, OrderInput

COLUMNS = "id, order_number, customer_id, product_id, quantity, ordered_at, status, refund_status"


# infrastructure: the orders table
class OrderDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def list_orders(self) -> list[Order]:
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(f"SELECT {COLUMNS} FROM orders ORDER BY id")
            rows = await cur.fetchall()
        return [Order.model_validate(row) for row in rows]

    async def create_order(
        self, body: OrderInput
    ) -> Order | Literal["duplicate", "unknown_reference"]:
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "INSERT INTO orders (order_number, customer_id, product_id, quantity, "
                    "ordered_at, status, refund_status) "
                    f"VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING {COLUMNS}",
                    (
                        body.order_number,
                        body.customer_id,
                        body.product_id,
                        body.quantity,
                        body.ordered_at,
                        body.status,
                        body.refund_status,
                    ),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return "duplicate"
        except errors.ForeignKeyViolation:
            return "unknown_reference"
        return Order.model_validate(row)

    async def update_order(
        self, order_id: int, body: OrderInput
    ) -> Order | Literal["missing", "duplicate", "unknown_reference", "in_use"]:
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "UPDATE orders SET order_number = %s, customer_id = %s, product_id = %s, "
                    "quantity = %s, ordered_at = %s, status = %s, refund_status = %s "
                    f"WHERE id = %s RETURNING {COLUMNS}",
                    (
                        body.order_number,
                        body.customer_id,
                        body.product_id,
                        body.quantity,
                        body.ordered_at,
                        body.status,
                        body.refund_status,
                        order_id,
                    ),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return "duplicate"
        except errors.ForeignKeyViolation as error:
            # orders_customer_id_fkey and orders_product_id_fkey reject unknown references.
            # refund_actions_order_number_fkey blocks renaming an order the refund ledger uses.
            if (error.diag.constraint_name or "").startswith("orders_"):
                return "unknown_reference"
            return "in_use"
        return Order.model_validate(row) if row else "missing"

    async def delete_order(self, order_id: int) -> Literal["deleted", "missing", "in_use"]:
        try:
            async with self.pool.connection() as conn, conn.cursor() as cur:
                await cur.execute("DELETE FROM orders WHERE id = %s", (order_id,))
                deleted = cur.rowcount == 1
        except errors.ForeignKeyViolation:
            return "in_use"
        return "deleted" if deleted else "missing"
