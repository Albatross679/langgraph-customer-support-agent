from typing import Literal

from pydantic import BaseModel, Field


class ProductInput(BaseModel):
    title: str = Field(min_length=1, max_length=300, description="Movie or box set title")
    format: Literal["Blu-ray", "DVD", "4K UHD", "box set"] = Field(description="Physical format")
    sku: str = Field(min_length=1, max_length=100, description="Unique stock keeping unit")
    price_cents: int = Field(ge=0, description="Unit price in US cents")


class Product(ProductInput):
    id: int = Field(description="Product id")


class ProductList(BaseModel):
    products: list[Product] = Field(description="Every product, ordered by id")
