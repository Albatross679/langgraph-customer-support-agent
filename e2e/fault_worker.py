"""The production worker with one fault: it can hang right after committing a refund decision.

Only e2e/compose.e2e.yaml mounts this file into the worker container. A test arms one run id in
Redis before approving it, waits for eval:committed:<run id>, then kills the worker, so the
refund is committed but its graph step is not checkpointed.
"""

import asyncio

import main
from refunds.refund_db import RefundDB


class FaultRefundDB(RefundDB):
    def __init__(self, pool, redis):
        super().__init__(pool)
        self.redis = redis

    async def record_decision(self, proposal, approved, request_id):
        outcome = await super().record_decision(proposal, approved, request_id)
        if await self.redis.delete(f"eval:arm-crash:{request_id}"):
            await self.redis.set(f"eval:committed:{request_id}", "1")
            await asyncio.sleep(120)
        return outcome


async def startup(ctx):
    await main.startup(ctx, make_refund_db=FaultRefundDB)


# arq reads settings from the class __dict__, so every setting is copied, not inherited.
WorkerSettings = type(
    "WorkerSettings",
    (),
    {
        **{
            name: value
            for name, value in vars(main.WorkerSettings).items()
            if not name.startswith("__")
        },
        "on_startup": startup,
    },
)
