"""Kill the worker after a refund commits but before its graph step is checkpointed."""

import asyncio

import pytest
from redis.asyncio import Redis

from stack import REDIS_URL, compose, new_order, poll, scalar

pytestmark = pytest.mark.stack


async def test_worker_killed_after_refund_commit_refunds_once(api):
    number = new_order()
    created = (await api.post("/runs", json={"message": f"Refund {number}"})).json()
    run_id = created["run_id"]
    await poll(api, run_id, "awaiting_approval")
    redis = Redis.from_url(REDIS_URL)
    try:
        await redis.set(f"eval:arm-crash:{run_id}", "1")
        await api.post(f"/runs/{run_id}/decision", json={"decision": "approve"})
        for _ in range(300):
            if await redis.get(f"eval:committed:{run_id}"):
                break
            await asyncio.sleep(0.1)
        else:
            raise TimeoutError("The refund never committed")
        await asyncio.to_thread(compose, "kill", "-s", "SIGKILL", "worker")
        # Losing Redis too removes the dead worker's thread lock and queue.
        await redis.flushdb()
        await asyncio.to_thread(compose, "up", "-d", "--no-deps", "worker")
    finally:
        await redis.aclose()
    completed = await poll(api, run_id, "completed")
    assert completed["answer"] == "The simulated refund was approved."
    assert scalar("SELECT count(*) FROM refund_actions WHERE order_number = %s", number) == 1
    assert scalar("SELECT count(*) FROM refund_decisions WHERE request_id = %s", run_id) == 1
