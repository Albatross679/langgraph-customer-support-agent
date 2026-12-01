from fastapi import APIRouter, Depends, Request

from limits.limit_actions import LimitActions
from limits.models import DailyRunLimit

router = APIRouter(prefix="/settings", tags=["settings"])


def get_limit_actions(request: Request) -> LimitActions:
    return request.app.state.limit_actions


@router.get("/daily-run-limit", response_model=DailyRunLimit)
async def get_daily_run_limit_route(
    actions: LimitActions = Depends(get_limit_actions),
) -> DailyRunLimit:
    return await actions.daily_run_limit()


@router.put("/daily-run-limit", response_model=DailyRunLimit)
async def set_daily_run_limit_route(
    body: DailyRunLimit, actions: LimitActions = Depends(get_limit_actions)
) -> DailyRunLimit:
    return await actions.set_daily_run_limit(body)
