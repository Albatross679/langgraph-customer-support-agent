import json
import uuid
from datetime import UTC, datetime

import psycopg
import pytest
from redis.asyncio import Redis

from stack import DATABASE_URL, REDIS_URL, new_order, poll, scalar

pytestmark = pytest.mark.stack


async def test_two_conversations_about_one_order_refund_it_once(api):
    number = new_order()
    runs = []
    for _ in range(2):
        response = await api.post("/runs", json={"message": f"Refund damaged {number}"})
        runs.append(response.json())
    for run in runs:
        await poll(api, run["run_id"], "awaiting_approval")
    for run, decision in zip(runs, ["approve", "reject"], strict=True):
        assert (
            await api.post(f"/runs/{run['run_id']}/decision", json={"decision": decision})
        ).status_code == 202
        await poll(api, run["run_id"], "completed")
    assert (await api.get(f"/runs/{runs[1]['run_id']}")).json()["answer"] == (
        "The order already has an approved simulated refund. No additional action was applied."
    )
    replay = await api.post(f"/runs/{runs[0]['run_id']}/decision", json={"decision": "approve"})
    conflict = await api.post(f"/runs/{runs[0]['run_id']}/decision", json={"decision": "reject"})
    assert (replay.status_code, conflict.status_code) == (202, 409)
    assert scalar("SELECT refund_status FROM orders WHERE order_number = %s", number) == "approved"
    assert scalar("SELECT count(*) FROM refund_actions WHERE order_number = %s", number) == 1
    assert scalar("SELECT count(*) FROM refund_decisions WHERE order_number = %s", number) == 2


async def test_run_status_lives_in_postgres_not_redis(api):
    created = (await api.post("/runs", json={"message": "What is the returns policy?"})).json()
    await poll(api, created["run_id"], "completed")
    redis = Redis.from_url(REDIS_URL)
    try:
        assert await redis.keys("run:*") == []
    finally:
        await redis.aclose()
    listed = (await api.get("/runs", params={"limit": 100})).json()["runs"]
    assert created["run_id"] in [run["run_id"] for run in listed]


async def test_approval_uses_the_checkpointed_amount_not_a_recalculated_one(api):
    number = new_order()
    created = (await api.post("/runs", json={"message": f"Refund {number}"})).json()
    paused = await poll(api, created["run_id"], "awaiting_approval")
    assert paused["proposed_refund"]["amount_cents"] == 2999
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("UPDATE orders SET quantity = 2 WHERE order_number = %s", (number,))
    await api.post(f"/runs/{created['run_id']}/decision", json={"decision": "approve"})
    completed = await poll(api, created["run_id"], "completed")
    assert "amount changed" in completed["answer"]
    assert completed["proposed_refund"]["amount_cents"] == 2999
    assert scalar("SELECT refund_status FROM orders WHERE order_number = %s", number) == "none"
    assert scalar("SELECT count(*) FROM refund_actions WHERE order_number = %s", number) == 0


async def test_old_model_written_refund_answer_shows_the_committed_outcome(api):
    run_id = str(uuid.uuid4())
    original = "Your refund is under review. We will update you."
    outcome = "No simulated refund was applied: order amount changed; start a new review."
    payload = {
        "run_id": run_id,
        "thread_id": str(uuid.uuid4()),
        "status": "completed",
        "created_at": datetime.now(UTC).isoformat(),
        "route": {"lane": "billing", "handler": "refund", "rationale": "Synthetic legacy result"},
        "answer": original,
    }
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO support_runs (run_id, payload, decision) VALUES (%s, %s::jsonb, 'approve')",
            (run_id, json.dumps(payload)),
        )
        conn.execute(
            "INSERT INTO refund_decisions (request_id, order_number, approved, outcome) "
            "VALUES (%s, 'synthetic-legacy', true, %s)",
            (run_id, outcome),
        )
    assert (await api.get(f"/runs/{run_id}")).json()["answer"] == outcome
    listed = (await api.get("/runs", params={"limit": 100})).json()["runs"]
    assert next(run for run in listed if run["run_id"] == run_id)["answer"] == outcome
    replay = await api.post(f"/runs/{run_id}/decision", json={"decision": "approve"})
    assert replay.status_code == 202 and replay.json()["answer"] == outcome
    assert (
        scalar("SELECT payload->>'answer' FROM support_runs WHERE run_id = %s", run_id) == original
    )
