from typing import Literal

from psycopg import errors
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from customers.models import Customer, CustomerIdentity, CustomerInput, CustomerOrderRow


# infrastructure: the customers table
class CustomerDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def list_customers(self) -> list[Customer]:
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute("SELECT id, email, name FROM customers ORDER BY id")
            rows = await cur.fetchall()
        return [Customer.model_validate(row) for row in rows]

    async def create_customer(self, body: CustomerInput) -> Customer | None:
        """Return None when the email already belongs to another customer."""
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "INSERT INTO customers (email, name) VALUES (%s, %s) RETURNING id, email, name",
                    (body.email, body.name),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return None
        return Customer.model_validate(row)

    async def update_customer(
        self, customer_id: int, body: CustomerInput
    ) -> Customer | Literal["missing", "duplicate"]:
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "UPDATE customers SET email = %s, name = %s WHERE id = %s "
                    "RETURNING id, email, name",
                    (body.email, body.name, customer_id),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return "duplicate"
        return Customer.model_validate(row) if row else "missing"

    async def delete_customer(self, customer_id: int) -> Literal["deleted", "missing", "in_use"]:
        try:
            async with self.pool.connection() as conn, conn.cursor() as cur:
                await cur.execute("DELETE FROM customers WHERE id = %s", (customer_id,))
                deleted = cur.rowcount == 1
        except errors.ForeignKeyViolation:
            return "in_use"
        return "deleted" if deleted else "missing"

    async def identify_customer(self, name: str, email: str) -> CustomerIdentity | None:
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                "SELECT id, name, email FROM customers WHERE name = %s AND email = %s",
                (name, email),
            )
            row = await cur.fetchone()
        return CustomerIdentity.model_validate(row) if row else None

    async def customer_owns_order(self, customer_id: int, order_number: str) -> bool:
        async with self.pool.connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "SELECT 1 FROM orders WHERE customer_id = %s AND order_number = %s",
                (customer_id, order_number),
            )
            return await cur.fetchone() is not None

    async def customer_orders(self, customer_id: int) -> list[CustomerOrderRow]:
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT o.order_number, p.title, p.format AS media_format, o.quantity,
                       o.ordered_at::text AS ordered_at, o.status, o.refund_status,
                       EXISTS (
                         SELECT 1 FROM support_runs r
                         WHERE r.payload->>'status' = 'awaiting_approval'
                           AND r.payload->>'customer_id' = o.customer_id::text
                           AND r.payload->>'order_number' = o.order_number
                       ) AS awaiting_approval
                FROM orders o
                JOIN products p ON p.id = o.product_id
                WHERE o.customer_id = %s
                ORDER BY o.ordered_at DESC
                """,
                (customer_id,),
            )
            rows = await cur.fetchall()
        return [CustomerOrderRow.model_validate(row) for row in rows]
