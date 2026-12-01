import pytest
from fastapi.testclient import TestClient

from main import app
from runs.routes import get_run_actions
from tests.runs.sample_runs import PROPOSAL, RunActionsWithFakes, run


@pytest.fixture
def fakes():
    built = RunActionsWithFakes(
        [
            run(
                status="awaiting_approval",
                proposed_refund=PROPOSAL,
                customer_id=1,
                message="secret",
            ),
            run(run_id="done", status="completed"),
        ],
        daily_run_limit=1,
    )
    app.dependency_overrides[get_run_actions] = lambda: built.actions
    yield built
    app.dependency_overrides.clear()


@pytest.fixture
def client(fakes):
    return TestClient(app)


def test_create_run_route_when_daily_limit_is_reached(client):
    assert client.post("/runs", json={"message": "First"}).status_code == 202
    response = client.post("/runs", json={"message": "Second"})
    assert response.status_code == 429
    assert response.json()["detail"] == "Daily demo budget is used up, come back tomorrow."


@pytest.mark.parametrize(
    "body, status, detail",
    [
        (
            {"message": "x", "thread_id": "legacy"},
            403,
            "This support thread has no recorded owner. Start a new conversation.",
        ),
        (
            {"message": "x", "order_number": "ORD-1001"},
            422,
            "An order selection requires a customer identity",
        ),
        ({"message": ""}, 422, None),
    ],
    ids=["legacy thread", "order without identity", "empty message"],
)
def test_create_run_route_when_refused(client, body, status, detail):
    response = client.post("/runs", json=body)
    assert response.status_code == status
    if detail:
        assert response.json()["detail"] == detail


def test_get_run_route_hides_stored_only_fields(client):
    body = client.get("/runs/run-1").json()
    assert body["proposed_refund"]["amount_cents"] == 2999
    assert "message" not in body
    assert "customer_id" not in body


def test_get_run_route_when_missing(client):
    assert client.get("/runs/nope").status_code == 404


def test_list_runs_route_filters_paused_runs(client):
    body = client.get("/runs", params={"status": "awaiting_approval"}).json()
    assert [item["run_id"] for item in body["runs"]] == ["run-1"]
    assert (body["total"], body["limit"], body["offset"]) == (1, 25, 0)


def test_decide_run_route_replay_and_conflict(client, fakes):
    assert client.post("/runs/run-1/decision", json={"decision": "approve"}).status_code == 202
    assert client.post("/runs/run-1/decision", json={"decision": "approve"}).status_code == 202
    conflict = client.post("/runs/run-1/decision", json={"decision": "reject"})
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == (
        "Run is not awaiting approval or a conflicting decision exists"
    )


def test_get_customer_run_route_when_identity_is_wrong(client):
    response = client.get(
        "/customers/1/runs/run-1", params={"name": "Maya Chen", "email": "sam@example.test"}
    )
    assert response.status_code == 404
