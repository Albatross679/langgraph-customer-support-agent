from datetime import UTC, datetime

from customers.customer_actions import CustomerActions
from limits.limit_actions import LimitActions
from runs.models import Run
from runs.run_actions import RunActions
from tests.customers.fake_customer_db import FakeCustomerDB
from tests.customers.sample_data import MAYA, SAM, order_row
from tests.limits.fake_limit_db import FakeLimitDB
from tests.runs.fake_daily_run_counter import FakeDailyRunCounter
from tests.runs.fake_run_db import FakeRunDB
from tests.runs.fake_run_queue import FakeRunQueue

PROPOSAL = {"order_number": "ORD-1001", "amount_cents": 2999, "currency": "USD", "reason": "refund"}


def run(**changes) -> Run:
    values = {
        "run_id": "run-1",
        "thread_id": "thread-1",
        "status": "queued",
        "created_at": datetime(2025, 1, 1, tzinfo=UTC),
    }
    return Run.model_validate({**values, **changes})


class RunActionsWithFakes:
    """RunActions built on fakes, with each fake kept for assertions."""

    def __init__(self, runs: list[Run] | None = None, daily_run_limit: int = 50):
        self.db = FakeRunDB(runs)
        self.queue = FakeRunQueue()
        self.counter = FakeDailyRunCounter()
        self.limit_db = FakeLimitDB(daily_run_limit)
        self.customer_db = FakeCustomerDB([MAYA, SAM], orders={1: [order_row()]})
        self.actions = RunActions(
            self.db,
            self.queue,
            self.counter,
            CustomerActions(self.customer_db),
            LimitActions(self.limit_db, 50),
        )
