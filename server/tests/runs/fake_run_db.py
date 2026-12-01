from runs.models import Run, RunRecord


class FakeRunDB:
    """The same methods as RunDB, on dicts."""

    def __init__(self, runs: list[Run] | None = None):
        self.runs = {run.run_id: run for run in runs or []}
        self.decisions: dict[str, str] = {}
        self.outcomes: dict[str, str] = {}
        self.thread_owners: dict[str, str] = {}

    async def create_run(self, run: Run) -> None:
        self.runs[run.run_id] = run

    async def get_run(self, run_id: str) -> RunRecord | None:
        run = self.runs.get(run_id)
        return RunRecord(run=run, refund_outcome=self.outcomes.get(run_id)) if run else None

    async def list_runs(self, status, limit, offset):
        runs = [run for run in self.runs.values() if status is None or run.status == status]
        runs.sort(key=lambda run: run.created_at.timestamp() if run.created_at else 0, reverse=True)
        page = runs[offset : offset + limit]
        return [await self.get_run(run.run_id) for run in page], len(runs)

    async def claim_decision(self, run_id: str, decision: str) -> bool:
        run = self.runs.get(run_id)
        if run_id not in self.decisions and run and run.status == "awaiting_approval":
            self.decisions[run_id] = decision
        return self.decisions.get(run_id) == decision

    async def thread_owner(self, thread_id: str) -> str | None:
        return self.thread_owners.get(thread_id)

    async def create_thread_owner(self, thread_id: str, owner: str) -> None:
        if thread_id in self.thread_owners:
            raise ValueError("Thread owner already exists")
        self.thread_owners[thread_id] = owner
