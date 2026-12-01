from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from orders.errors import (
    DuplicateOrderError,
    OrderInUseError,
    OrderNotFoundError,
    UnknownOrderReferenceError,
)
from orders.models import Order, OrderInput, OrderList
from orders.order_actions import OrderActions

router = APIRouter(prefix="/orders", tags=["orders"])

NOT_FOUND = "Order not found"
DUPLICATE = "An order with one of these unique values already exists."
UNKNOWN_REFERENCE = "The customer or product for this order does not exist."
IN_USE = "Cannot change this row because related records still reference it."


def get_order_actions(request: Request) -> OrderActions:
    return request.app.state.order_actions


@router.get("", response_model=OrderList)
async def list_orders_route(actions: OrderActions = Depends(get_order_actions)) -> OrderList:
    return await actions.list_orders()


@router.post("", response_model=Order, status_code=status.HTTP_201_CREATED)
async def create_order_route(
    body: OrderInput, actions: OrderActions = Depends(get_order_actions)
) -> Order:
    try:
        return await actions.create_order(body)
    except DuplicateOrderError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error
    except UnknownOrderReferenceError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, UNKNOWN_REFERENCE) from error


@router.put("/{order_id}", response_model=Order)
async def update_order_route(
    order_id: int, body: OrderInput, actions: OrderActions = Depends(get_order_actions)
) -> Order:
    try:
        return await actions.update_order(order_id, body)
    except OrderNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except DuplicateOrderError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error
    except UnknownOrderReferenceError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, UNKNOWN_REFERENCE) from error
    except OrderInUseError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, IN_USE) from error


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order_route(
    order_id: int, actions: OrderActions = Depends(get_order_actions)
) -> Response:
    try:
        await actions.delete_order(order_id)
    except OrderNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except OrderInUseError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cannot delete this row because related records still reference it.",
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
