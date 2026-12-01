from fastapi.testclient import TestClient

from limits.limit_actions import LimitActions
from limits.routes import get_limit_actions
from main import app
from tests.limits.fake_limit_db import FakeLimitDB


def test_daily_run_limit_routes():
    app.dependency_overrides[get_limit_actions] = lambda: LimitActions(FakeLimitDB(), 50)
    client = TestClient(app)
    try:
        assert client.get("/settings/daily-run-limit").json() == {"daily_run_limit": 50}
        assert client.put("/settings/daily-run-limit", json={"daily_run_limit": 0}).json() == {
            "daily_run_limit": 0
        }
        assert (
            client.put("/settings/daily-run-limit", json={"daily_run_limit": -1}).status_code == 422
        )
    finally:
        app.dependency_overrides.clear()
