from products.models import Product, ProductInput


class FakeProductDB:
    """The same methods as ProductDB, on a dict."""

    def __init__(self, products: list[Product] | None = None, in_use: set[int] | None = None):
        self.products = {product.id: product for product in products or []}
        self.in_use = in_use or set()

    async def list_products(self) -> list[Product]:
        return sorted(self.products.values(), key=lambda product: product.id)

    async def create_product(self, body: ProductInput) -> Product | None:
        if any(product.sku == body.sku for product in self.products.values()):
            return None
        product = Product(id=max(self.products, default=0) + 1, **body.model_dump())
        self.products[product.id] = product
        return product

    async def update_product(self, product_id: int, body: ProductInput):
        if product_id not in self.products:
            return "missing"
        if any(p.sku == body.sku and p.id != product_id for p in self.products.values()):
            return "duplicate"
        self.products[product_id] = Product(id=product_id, **body.model_dump())
        return self.products[product_id]

    async def delete_product(self, product_id: int):
        if product_id not in self.products:
            return "missing"
        if product_id in self.in_use:
            return "in_use"
        del self.products[product_id]
        return "deleted"
