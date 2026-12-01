from health.models import HealthStatus


# application: liveness and readiness
class HealthActions:
    def __init__(self, check):
        self.health_check = check

    async def ready(self) -> HealthStatus:
        await self.health_check.check()
        return HealthStatus(status="ready")
