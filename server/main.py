"""Startup for the FastAPI process: builds every object once and adds each feature's router."""

import os
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from dotenv import load_dotenv
from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from customers import routes as customers_routes
from customers.customer_actions import CustomerActions
from customers.customer_db import CustomerDB
from health import routes as health_routes
from health.health_actions import HealthActions
from health.health_check import HealthCheck
from limits import routes as limits_routes
from limits.limit_actions import LimitActions
from limits.limit_db import LimitDB
from orders import routes as orders_routes
from orders.order_actions import OrderActions
from orders.order_db import OrderDB
from products import routes as products_routes
from products.product_actions import ProductActions
from products.product_db import ProductDB
from runs import routes as runs_routes
from runs.daily_run_counter import DailyRunCounter
from runs.run_actions import RunActions
from runs.run_db import RunDB
from runs.run_queue import RunQueue

load_dotenv()


def default_daily_run_limit() -> int:
    """Used only until an employee first saves a limit. 0 turns the limit off."""
    limit = int(os.environ.get("DAILY_RUN_LIMIT", "50"))
    if limit < 0:
        raise ValueError("DAILY_RUN_LIMIT must be 0 or more")
    return limit


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = AsyncConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=10, open=False)
    await pool.open(wait=True, timeout=30)
    try:
        redis = await create_pool(RedisSettings.from_dsn(os.environ["REDIS_URL"]))
        try:
            customer_actions = CustomerActions(CustomerDB(pool))
            limit_actions = LimitActions(LimitDB(pool), default_daily_run_limit())
            app.state.customer_actions = customer_actions
            app.state.limit_actions = limit_actions
            app.state.product_actions = ProductActions(ProductDB(pool))
            app.state.order_actions = OrderActions(OrderDB(pool))
            app.state.run_actions = RunActions(
                RunDB(pool),
                RunQueue(redis),
                DailyRunCounter(redis),
                customer_actions,
                limit_actions,
            )
            app.state.health_actions = HealthActions(HealthCheck(pool, redis))
            yield
        finally:
            await redis.aclose()
    finally:
        await pool.close()


# nginx forwards /api/ here and removes the prefix. root_path keeps the /docs links correct.
app = FastAPI(
    title="Portfolio Support Copilot",
    version="0.3.0",
    root_path=os.environ.get("ROOT_PATH", ""),
    lifespan=lifespan,
)
app.include_router(health_routes.router)
app.include_router(customers_routes.router)
app.include_router(products_routes.router)
app.include_router(orders_routes.router)
app.include_router(runs_routes.router)
app.include_router(limits_routes.router)
