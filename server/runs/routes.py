from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from customers.errors import CustomerNotFoundError
from runs.errors import (
    DailyLimitReachedError,
    DecisionConflictError,
    OrderNeedsCustomerError,
    OrderNotOwnedError,
    RunNotFoundError,
    ThreadOwnerMismatchError,
    ThreadOwnerMissingError,
)
from runs.models import (
    DecisionRequest,
    Run,
    RunCreated,
    RunList,
    RunRequest,
    RunState,
    RunStatus,
)
from runs.run_actions import RunActions

router = APIRouter(tags=["runs"])


def get_run_actions(request: Request) -> RunActions:
    return request.app.state.run_actions


@router.post("/runs", response_model=RunCreated, status_code=status.HTTP_202_ACCEPTED)
async def create_run_route(
    body: RunRequest, actions: RunActions = Depends(get_run_actions)
) -> RunCreated:
    try:
        return await actions.create_run(body)
    except CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found") from error
    except OrderNotOwnedError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Order not found") from error
    except OrderNeedsCustomerError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "An order selection requires a customer identity",
        ) from error
    except ThreadOwnerMissingError as error:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This support thread has no recorded owner. Start a new conversation.",
        ) from error
    except ThreadOwnerMismatchError as error:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This support thread cannot be continued with this customer identity.",
        ) from error
    except DailyLimitReachedError as error:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Daily demo budget is used up, come back tomorrow.",
        ) from error


@router.get("/runs", response_model=RunList)
async def list_runs_route(
    run_status: Annotated[RunState | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
    actions: RunActions = Depends(get_run_actions),
) -> RunList:
    return await actions.list_runs(run_status, limit, offset)


@router.get("/runs/{run_id}", response_model=RunStatus)
async def get_run_route(run_id: str, actions: RunActions = Depends(get_run_actions)) -> Run:
    try:
        return await actions.get_run(run_id)
    except RunNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found") from error


@router.post(
    "/runs/{run_id}/decision", response_model=RunStatus, status_code=status.HTTP_202_ACCEPTED
)
async def decide_run_route(
    run_id: str, body: DecisionRequest, actions: RunActions = Depends(get_run_actions)
) -> Run:
    try:
        return await actions.decide_run(run_id, body)
    except RunNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found") from error
    except DecisionConflictError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Run is not awaiting approval or a conflicting decision exists",
        ) from error


@router.get("/customers/{customer_id}/runs/{run_id}", response_model=RunStatus)
async def get_customer_run_route(
    customer_id: int,
    run_id: str,
    name: str,
    email: str,
    actions: RunActions = Depends(get_run_actions),
) -> Run:
    try:
        return await actions.get_customer_run(customer_id, name, email, run_id)
    except CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found") from error
    except RunNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found") from error
