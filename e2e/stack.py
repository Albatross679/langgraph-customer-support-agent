"""Addresses of the stack that compose.e2e.yaml starts, and small helpers for the tests."""

import asyncio
import os
import subprocess
import uuid
from pathlib import Path

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
PROJECT = os.environ.get("E2E_PROJECT", "support-e2e")
APP_URL = f"http://127.0.0.1:{os.environ.get('E2E_APP_PORT', '18080')}"
API_URL = f"{APP_URL}/api"
DATABASE_URL = (
    f"postgresql://postgres:postgres@127.0.0.1:{os.environ.get('E2E_POSTGRES_PORT', '15482')}"
    "/support_copilot"
)
REDIS_URL = f"redis://127.0.0.1:{os.environ.get('E2E_REDIS_PORT', '16382')}/0"


def compose(*args: str) -> None:
    subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            PROJECT,
            "-f",
            "compose.yaml",
            "-f",
            "e2e/compose.e2e.yaml",
            *args,
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )


def new_order(quantity: int = 1) -> str:
    """Insert an order for customer 1 of product 1 (2999 cents) and return its number."""
    number = "ORD-" + str(uuid.uuid4().int)[:14]
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "INSERT INTO orders (order_number, customer_id, product_id, quantity, ordered_at) "
            "VALUES (%s, 1, 1, %s, now())",
            (number, quantity),
        )
    return number


def scalar(sql: str, *params):
    with psycopg.connect(DATABASE_URL) as conn:
        return conn.execute(sql, params).fetchone()[0]


async def poll(client: httpx.AsyncClient, run_id: str, status: str, path: str = "") -> dict:
    for _ in range(600):
        response = await client.get(path or f"/runs/{run_id}")
        response.raise_for_status()
        run = response.json()
        assert run["status"] != "failed", run
        if run["status"] == status:
            return run
        await asyncio.sleep(0.1)
    raise TimeoutError(f"{run_id} never reached {status}")
