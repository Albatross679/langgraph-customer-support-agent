from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from customers.customer_actions import CustomerActions
from customers.errors import CustomerInUseError, CustomerNotFoundError, DuplicateCustomerError
from customers.models import (
    Customer,
    CustomerIdentificationRequest,
    CustomerIdentificationResponse,
    CustomerInput,
    CustomerList,
    CustomerOrderList,
)

router = APIRouter(prefix="/customers", tags=["customers"])

NOT_FOUND = "Customer not found"
DUPLICATE = "A customer with one of these unique values already exists."
IN_USE = "Cannot delete this row because related records still reference it."


def get_customer_actions(request: Request) -> CustomerActions:
    return request.app.state.customer_actions


@router.get("", response_model=CustomerList)
async def list_customers_route(
    actions: CustomerActions = Depends(get_customer_actions),
) -> CustomerList:
    return await actions.list_customers()


@router.post("", response_model=Customer, status_code=status.HTTP_201_CREATED)
async def create_customer_route(
    body: CustomerInput, actions: CustomerActions = Depends(get_customer_actions)
) -> Customer:
    try:
        return await actions.create_customer(body)
    except DuplicateCustomerError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error


@router.put("/{customer_id}", response_model=Customer)
async def update_customer_route(
    customer_id: int, body: CustomerInput, actions: CustomerActions = Depends(get_customer_actions)
) -> Customer:
    try:
        return await actions.update_customer(customer_id, body)
    except CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except DuplicateCustomerError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, DUPLICATE) from error


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer_route(
    customer_id: int, actions: CustomerActions = Depends(get_customer_actions)
) -> Response:
    try:
        await actions.delete_customer(customer_id)
    except CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
    except CustomerInUseError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, IN_USE) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/identify", response_model=CustomerIdentificationResponse)
async def identify_customer_route(
    body: CustomerIdentificationRequest, actions: CustomerActions = Depends(get_customer_actions)
) -> CustomerIdentificationResponse:
    return CustomerIdentificationResponse(
        customer=await actions.identify_customer(body.name, body.email)
    )


@router.get("/{customer_id}/orders", response_model=CustomerOrderList)
async def list_own_orders_route(
    customer_id: int,
    name: str,
    email: str,
    actions: CustomerActions = Depends(get_customer_actions),
) -> CustomerOrderList:
    try:
        return await actions.list_own_orders(customer_id, name, email)
    except CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from error
