from fastapi.testclient import TestClient

from health.health_actions import HealthActions
from health.routes import get_health_actions
from main import app


class FakeHealthCheck:
    def __init__(self, error: Exception | None = None):
        self.error = error

    async def check(self) -> None:
        if self.error:
            raise self.error


def test_ready_route():
    app.dependency_overrides[get_health_actions] = lambda: HealthActions(FakeHealthCheck())
    try:
        assert TestClient(app).get("/ready").json() == {"status": "ready"}
        assert TestClient(app).get("/health").json() == {"status": "ok"}
    finally:
        app.dependency_overrides.clear()


def test_ready_route_when_redis_is_down():
    app.dependency_overrides[get_health_actions] = lambda: HealthActions(
        FakeHealthCheck(ConnectionError("redis down"))
    )
    try:
        response = TestClient(app, raise_server_exceptions=False).get("/ready")
        assert response.status_code == 500
    finally:
        app.dependency_overrides.clear()
