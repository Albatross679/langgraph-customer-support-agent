import uuid
from datetime import UTC, datetime

from runs.errors import (
    DailyLimitReachedError,
    DecisionConflictError,
    OrderNeedsCustomerError,
    OrderNotOwnedError,
    RunNotFoundError,
    ThreadOwnerMismatchError,
    ThreadOwnerMissingError,
)
from runs.logic import (
    daily_run_key,
    message_preview,
    project_action_answer,
    seconds_until_next_utc_day,
    thread_owner,
    thread_problem,
)
from runs.models import (
    DecisionRequest,
    ResumeAgentJob,
    Run,
    RunAgentJob,
    RunCreated,
    RunList,
    RunRequest,
    RunState,
)


# application: submitting, reading and deciding support runs
class RunActions:
    def __init__(self, db, queue, counter, customer_actions, limit_actions):
        self.db = db
        self.queue = queue
        self.counter = counter
        self.customer_actions = customer_actions
        self.limit_actions = limit_actions

    async def create_run(self, body: RunRequest) -> RunCreated:
        customer_id = await self._checked_customer_id(body)
        owner = thread_owner(customer_id)
        if body.thread_id is not None:
            problem = thread_problem(await self.db.thread_owner(body.thread_id), owner)
            if problem == "no owner":
                raise ThreadOwnerMissingError()
            if problem == "other owner":
                raise ThreadOwnerMismatchError()
        limit = (await self.limit_actions.daily_run_limit()).daily_run_limit
        now = datetime.now(UTC)
        if limit and not await self.counter.claim(
            daily_run_key(now), limit, seconds_until_next_utc_day(now)
        ):
            raise DailyLimitReachedError()
        thread_id = body.thread_id or str(uuid.uuid4())
        if body.thread_id is None:
            await self.db.create_thread_owner(thread_id, owner)
        run = Run(
            run_id=str(uuid.uuid4()),
            thread_id=thread_id,
            status="queued",
            created_at=now,
            message_preview=message_preview(body.message),
            message=body.message,
            customer_id=customer_id,
            order_number=body.order_number,
        )
        # The stored run comes first. If the enqueue fails, the worker's recovery finds the run.
        await self.db.create_run(run)
        await self.queue.enqueue_run(
            RunAgentJob(
                run_id=run.run_id,
                thread_id=thread_id,
                message=body.message,
                customer_id=customer_id,
                order_number=body.order_number,
            )
        )
        return RunCreated(run_id=run.run_id, thread_id=thread_id)

    async def get_run(self, run_id: str) -> Run:
        record = await self.db.get_run(run_id)
        if record is None:
            raise RunNotFoundError()
        return project_action_answer(record.run, record.refund_outcome)

    async def get_customer_run(self, customer_id: int, name: str, email: str, run_id: str) -> Run:
        await self.customer_actions.require_customer(customer_id, name, email)
        run = await self.get_run(run_id)
        if run.customer_id != customer_id:
            raise RunNotFoundError()
        return run

    async def list_runs(self, status: RunState | None, limit: int, offset: int) -> RunList:
        records, total = await self.db.list_runs(status, limit, offset)
        runs = [project_action_answer(record.run, record.refund_outcome) for record in records]
        return RunList(runs=runs, total=total, limit=limit, offset=offset)

    async def decide_run(self, run_id: str, body: DecisionRequest) -> Run:
        run = await self.get_run(run_id)
        # Check and record in one database step, so two clicks cannot record two decisions.
        if not await self.db.claim_decision(run_id, body.decision):
            raise DecisionConflictError()
        if run.status != "completed":
            # A replay before completion queues the same job id again, which the queue ignores.
            await self.queue.enqueue_resume(
                ResumeAgentJob(run_id=run_id, thread_id=run.thread_id, decision=body.decision)
            )
        return await self.get_run(run_id)

    async def _checked_customer_id(self, body: RunRequest) -> int | None:
        if body.customer is None:
            if body.order_number:
                raise OrderNeedsCustomerError()
            return None
        customer = body.customer
        await self.customer_actions.require_customer(customer.id, customer.name, customer.email)
        if body.order_number and not await self.customer_actions.customer_owns_order(
            customer.id, body.order_number
        ):
            raise OrderNotOwnedError()
        return customer.id
