import asyncio
import logging

from langgraph.types import Command
from redis.exceptions import RedisError

from runs.errors import RunNotOwnedError, ThreadBusyError
from runs.logic import new_run_input, paused_refund, run_update
from runs.models import (
    RecoverAgentJob,
    ResumeAgentJob,
    RunAgentJob,
    RunUpdate,
)

logger = logging.getLogger(__name__)


# application: running, resuming and recovering support runs on the graph
class RunActions:
    def __init__(self, graph, db, thread_lock, queue):
        self.graph = graph
        self.db = db
        self.thread_lock = thread_lock
        self.queue = queue

    async def run(self, job: RunAgentJob) -> RunUpdate:
        return await self._execute(
            job.run_id,
            job.thread_id,
            graph_input=new_run_input(job.run_id, job.message, job.customer_id, job.order_number),
        )

    async def resume(self, job: ResumeAgentJob) -> RunUpdate:
        return await self._execute(job.run_id, job.thread_id, decision=job.decision)

    async def recover(self, job: RecoverAgentJob) -> RunUpdate | None:
        """Continue an unfinished run from its stored record, with its recorded decision if any."""
        stored = await self.db.get_run(job.run_id)
        if stored is None or stored.run.status in {"completed", "failed"}:
            return None
        run = stored.run
        if stored.decision:
            return await self._execute(run.run_id, run.thread_id, decision=stored.decision)
        return await self._execute(
            run.run_id,
            run.thread_id,
            graph_input=new_run_input(
                run.run_id, run.message or "", run.customer_id, run.order_number
            ),
        )

    async def recover_unfinished(self) -> None:
        """Queue every unfinished run whose thread no live worker holds."""
        for stored in await self.db.unfinished_runs():
            if not await self.thread_lock.is_held(stored.run.thread_id):
                await self.queue.enqueue_recovery(RecoverAgentJob(run_id=stored.run.run_id))

    async def _execute(
        self,
        run_id: str,
        thread_id: str,
        *,
        graph_input: dict | None = None,
        decision: str | None = None,
    ) -> RunUpdate:
        config = {"configurable": {"thread_id": thread_id}}
        try:
            async with self.thread_lock.hold(thread_id):
                previous = await self.graph.aget_state(config)
                same_run = previous.values.get("run_id") == run_id
                paused = paused_refund(previous.tasks) is not None
                if decision and not same_run:
                    raise RunNotOwnedError("Run does not own the paused thread checkpoint")
                if not same_run and paused:
                    raise ThreadBusyError("Thread already has a run awaiting approval")
                await self.db.update_run(run_id, RunUpdate(status="running"))
                if same_run:
                    # The run started before. Resume a pause, or finish steps a crash cut short.
                    if paused and decision:
                        await self.graph.ainvoke(Command(resume=decision), config=config)
                    elif previous.next and not paused:
                        await self.graph.ainvoke(None, config=config)
                else:
                    await self.graph.ainvoke(graph_input, config=config)
                snapshot = await self.graph.aget_state(config)
                update = run_update(snapshot.values, paused_refund(snapshot.tasks))
                await self.db.update_run(run_id, update)
                return update
        except asyncio.CancelledError:
            # Keep the run recoverable. A committed refund must not be reported as lost.
            logger.warning("run %s cancelled; checkpoint recovery will retry", run_id)
            raise
        except RedisError:
            # Losing the lock or queue is not a graph failure. PostgreSQL still holds the run.
            logger.exception("run %s lost Redis access; checkpoint recovery will retry", run_id)
            raise
        except Exception as error:
            logger.exception("run %s failed", run_id)
            await self.db.update_run(run_id, RunUpdate(status="failed", error=str(error)))
            raise
