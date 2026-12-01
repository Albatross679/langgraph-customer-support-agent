from runs.models import Run, RunUpdate, StoredRun


class FakeRunDB:
    """The same methods as RunDB, on a dict."""

    def __init__(self, runs: list[Run] | None = None, decisions: dict[str, str] | None = None):
        self.runs = {run.run_id: run for run in runs or []}
        self.decisions = decisions or {}
        self.updates: list[tuple[str, dict]] = []

    async def get_run(self, run_id: str) -> StoredRun | None:
        run = self.runs.get(run_id)
        return StoredRun(run=run, decision=self.decisions.get(run_id)) if run else None

    async def update_run(self, run_id: str, update: RunUpdate) -> None:
        values = update.model_dump(mode="json", exclude_unset=True)
        self.updates.append((run_id, values))
        if run_id in self.runs:
            self.runs[run_id] = Run.model_validate(
                {**self.runs[run_id].model_dump(mode="json"), **values}
            )

    async def unfinished_runs(self) -> list[StoredRun]:
        return [
            await self.get_run(run.run_id)
            for run in self.runs.values()
            if run.status in {"queued", "running"}
            or (run.status == "awaiting_approval" and run.run_id in self.decisions)
        ]
