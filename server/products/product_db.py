from typing import Literal

from psycopg import errors
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from products.models import Product, ProductInput

COLUMNS = "id, title, format, sku, price_cents"


# infrastructure: the products table
class ProductDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def list_products(self) -> list[Product]:
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(f"SELECT {COLUMNS} FROM products ORDER BY id")
            rows = await cur.fetchall()
        return [Product.model_validate(row) for row in rows]

    async def create_product(self, body: ProductInput) -> Product | None:
        """Return None when the SKU already belongs to another product."""
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "INSERT INTO products (title, format, sku, price_cents) "
                    f"VALUES (%s, %s, %s, %s) RETURNING {COLUMNS}",
                    (body.title, body.format, body.sku, body.price_cents),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return None
        return Product.model_validate(row)

    async def update_product(
        self, product_id: int, body: ProductInput
    ) -> Product | Literal["missing", "duplicate"]:
        try:
            async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "UPDATE products SET title = %s, format = %s, sku = %s, price_cents = %s "
                    f"WHERE id = %s RETURNING {COLUMNS}",
                    (body.title, body.format, body.sku, body.price_cents, product_id),
                )
                row = await cur.fetchone()
        except errors.UniqueViolation:
            return "duplicate"
        return Product.model_validate(row) if row else "missing"

    async def delete_product(self, product_id: int) -> Literal["deleted", "missing", "in_use"]:
        try:
            async with self.pool.connection() as conn, conn.cursor() as cur:
                await cur.execute("DELETE FROM products WHERE id = %s", (product_id,))
                deleted = cur.rowcount == 1
        except errors.ForeignKeyViolation:
            return "in_use"
        return "deleted" if deleted else "missing"
