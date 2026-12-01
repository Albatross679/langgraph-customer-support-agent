import httpx
import pytest

from stack import APP_URL, new_order, poll, scalar

pytestmark = pytest.mark.stack


async def test_refund_pauses_until_an_employee_approves(api):
    number = new_order()
    created = (
        await api.post("/runs", json={"message": f"My damaged disc {number} needs a refund."})
    ).json()
    paused = await poll(api, created["run_id"], "awaiting_approval")
    assert paused["proposed_refund"] == {
        "order_number": number,
        "amount_cents": 2999,
        "currency": "USD",
        "reason": "refund",
    }
    assert scalar("SELECT refund_status FROM orders WHERE order_number = %s", number) == "none"
    assert (
        await api.post(f"/runs/{created['run_id']}/decision", json={"decision": "approve"})
    ).status_code == 202
    completed = await poll(api, created["run_id"], "completed")
    assert completed["answer"] == "The simulated refund was approved."
    assert scalar("SELECT refund_status FROM orders WHERE order_number = %s", number) == "approved"


async def test_policy_question_is_answered_from_the_help_documents(api):
    created = (await api.post("/runs", json={"message": "What is the returns policy?"})).json()
    completed = await poll(api, created["run_id"], "completed")
    assert completed["route"]["handler"] == "rag"
    assert "[returns.md]" in completed["answer"]


async def test_data_question_is_answered_from_store_data(api):
    created = (await api.post("/runs", json={"message": "count all customers"})).json()
    completed = await poll(api, created["run_id"], "completed")
    assert completed["route"]["handler"] == "sql"
    assert '"customer_count"' in completed["answer"]


async def test_customer_portal_shows_a_paused_refund_on_the_order(api):
    maya = {"id": 1, "name": "Maya Chen", "email": "maya@example.test"}
    identified = (
        await api.post("/customers/identify", json={"name": maya["name"], "email": maya["email"]})
    ).json()
    assert identified["customer"] == maya
    number = new_order()
    created = (
        await api.post(
            "/runs", json={"message": "Refund please", "customer": maya, "order_number": number}
        )
    ).json()
    query = {"name": maya["name"], "email": maya["email"]}
    await poll(
        api,
        created["run_id"],
        "awaiting_approval",
        f"/customers/1/runs/{created['run_id']}?name=Maya%20Chen&email=maya@example.test",
    )
    orders = (await api.get("/customers/1/orders", params=query)).json()["orders"]
    assert (
        next(o for o in orders if o["order_number"] == number)["refund_progress"]
        == "awaiting_approval"
    )
    other = await api.get(
        f"/customers/2/runs/{created['run_id']}",
        params={"name": "Sam Rivera", "email": "sam@example.test"},
    )
    assert other.status_code == 404


async def test_console_routes_and_api_docs_are_served(api):
    async with httpx.AsyncClient(base_url=APP_URL) as app:
        for path in ["/", "/employees", "/runs/some-run", "/employees/approvals"]:
            response = await app.get(path)
            assert response.status_code == 200
            assert '<div id="root">' in response.text
        docs = await app.get("/api/docs")
        assert "/api/openapi.json" in docs.text
        assert (await app.get("/api/openapi.json")).json()["info"][
            "title"
        ] == "Portfolio Support Copilot"
