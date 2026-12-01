from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from products.errors import DuplicateProductError, ProductInUseError, ProductNotFoundError
from products.models import Product, ProductInput, ProductList
from products.product_actions import ProductActions

router = APIRouter(prefix="/products", tags=["products"])

NOT_FOUND = "Product not found"
DUPLICATE = "A product with one of these unique values already exists."
IN_USE = "Cannot delete this row because related records still reference it."


def get_product_actions(request: Request) -> ProductActions:
    return request.app.state.product_actions


@router.get("", response_model=ProductList)
async def list_products_route(
    actions: ProductActions = Depends(get_product_actions),
) -> ProductList:
    return await actions.list_products()


@router.post("", response_model=Product, status_code=status.HTTP_201_CREATED)
async def create_product_route(
    body: ProductInput, actions: ProductActions = Depends(get_product_actions)
) -> Product:
    try:
        return await actions.create_product(body)
    except DuplicateProductError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error


@router.put("/{product_id}", response_model=Product)
async def update_product_route(
    product_id: int, body: ProductInput, actions: ProductActions = Depends(get_product_actions)
) -> Product:
    try:
        return await actions.update_product(product_id, body)
    except ProductNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except DuplicateProductError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product_route(
    product_id: int, actions: ProductActions = Depends(get_product_actions)
) -> Response:
    try:
        await actions.delete_product(product_id)
    except ProductNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except ProductInUseError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, IN_USE) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
