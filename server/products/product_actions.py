from products.errors import DuplicateProductError, ProductInUseError, ProductNotFoundError
from products.models import Product, ProductInput, ProductList


# application: one method per thing an employee asks about products
class ProductActions:
    def __init__(self, db):
        self.db = db

    async def list_products(self) -> ProductList:
        return ProductList(products=await self.db.list_products())

    async def create_product(self, body: ProductInput) -> Product:
        product = await self.db.create_product(body)
        if product is None:
            raise DuplicateProductError()
        return product

    async def update_product(self, product_id: int, body: ProductInput) -> Product:
        result = await self.db.update_product(product_id, body)
        if result == "missing":
            raise ProductNotFoundError()
        if result == "duplicate":
            raise DuplicateProductError()
        return result

    async def delete_product(self, product_id: int) -> None:
        result = await self.db.delete_product(product_id)
        if result == "missing":
            raise ProductNotFoundError()
        if result == "in_use":
            raise ProductInUseError()
