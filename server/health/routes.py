from fastapi import APIRouter, Depends, Request

from health.health_actions import HealthActions
from health.models import HealthStatus

router = APIRouter(tags=["health"])


def get_health_actions(request: Request) -> HealthActions:
    return request.app.state.health_actions


@router.get("/health", response_model=HealthStatus)
async def health_route() -> HealthStatus:
    return HealthStatus(status="ok")


@router.get("/ready", response_model=HealthStatus)
async def ready_route(actions: HealthActions = Depends(get_health_actions)) -> HealthStatus:
    return await actions.ready()
