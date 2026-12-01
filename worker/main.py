"""Startup for the worker process: builds everything once and registers the job functions."""

import logging
import os
from collections.abc import Callable

import httpx
from arq import cron
from arq.connections import RedisSettings
from dotenv import load_dotenv
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from help.document_files import DocumentFiles
from help.embedding_client import EmbeddingClient
from help.help_actions import HelpActions
from help.help_db import HelpDB
from refunds.refund_actions import RefundActions
from refunds.refund_db import RefundDB
from runs.chat_client import ChatClient
from runs.jobs import (
    recover_agent_job,
    recover_unfinished_runs_job,
    resume_agent_job,
    run_agent_job,
)
from runs.run_actions import RunActions
from runs.run_db import RunDB
from runs.run_queue import RunQueue
from runs.support_graph import build_support_graph
from runs.support_steps import SupportSteps
from runs.thread_lock import JOB_TIMEOUT_SECONDS, ThreadLock
from store_query.result_cache import ResultCache
from store_query.store_query_actions import StoreQueryActions
from store_query.store_query_db import StoreQueryDB

load_dotenv()
logging.basicConfig(level=logging.INFO)

OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")


def build_chat_model() -> ChatOpenRouter:
    """Fails at startup when OPENROUTER_API_KEY is empty, instead of on the first run."""
    return ChatOpenRouter(
        model=os.environ.get("OPENROUTER_MODEL", "openai/gpt-4.1-mini"),
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url=OPENROUTER_BASE_URL,
        temperature=0,
        max_tokens=1024,
        timeout=60_000,
        # A retry spends money again. Recovery retries a failed run deliberately instead.
        max_retries=0,
    )


def default_refund_db(pool: AsyncConnectionPool, redis) -> RefundDB:
    return RefundDB(pool)


async def startup(ctx: dict, make_refund_db: Callable[..., RefundDB] = default_refund_db) -> None:
    """Open connections, sync help documents, build the graph, and queue unfinished runs.

    make_refund_db lets the e2e fault-injection worker swap in a RefundDB that crashes on cue.
    """
    chat_model = build_chat_model()
    # The checkpointer needs autocommit, and every other class here opens its own transactions.
    pool = AsyncConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=2,
        max_size=10,
        open=False,
        kwargs={"autocommit": True},
    )
    await pool.open(wait=True, timeout=30)
    http = httpx.AsyncClient(timeout=60)
    try:
        checkpointer = AsyncPostgresSaver(pool)
        await checkpointer.setup()
        embedder = EmbeddingClient(
            http,
            OPENROUTER_BASE_URL,
            os.environ["OPENROUTER_API_KEY"],
            os.environ.get("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small"),
        )
        help_actions = HelpActions(HelpDB(pool), embedder, DocumentFiles())
        await help_actions.sync_documents()
        steps = SupportSteps(
            ChatClient(chat_model),
            help_actions,
            StoreQueryActions(StoreQueryDB(pool), ResultCache(ctx["redis"])),
            RefundActions(make_refund_db(pool, ctx["redis"])),
        )
        run_actions = RunActions(
            build_support_graph(steps, checkpointer),
            RunDB(pool),
            ThreadLock(ctx["redis"]),
            RunQueue(ctx["redis"]),
        )
        await run_actions.recover_unfinished()
    except BaseException:
        await http.aclose()
        await pool.close()
        raise
    ctx.update(pool=pool, http=http, steps=steps, run_actions=run_actions)


async def shutdown(ctx: dict) -> None:
    await ctx["http"].aclose()
    await ctx["pool"].close()


class WorkerSettings:
    functions = [run_agent_job, resume_agent_job, recover_agent_job]
    cron_jobs = [cron(recover_unfinished_runs_job, second={0, 15, 30, 45})]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(os.environ["REDIS_URL"])
    job_timeout = JOB_TIMEOUT_SECONDS
    max_tries = 1
    keep_result = 1
    health_check_interval = 10
