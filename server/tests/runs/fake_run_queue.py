from runs.models import ResumeAgentJob, RunAgentJob


class FakeRunQueue:
    def __init__(self):
        self.jobs: list[RunAgentJob | ResumeAgentJob] = []
        self.error: Exception | None = None

    async def enqueue_run(self, job: RunAgentJob) -> None:
        self._put(job)

    async def enqueue_resume(self, job: ResumeAgentJob) -> None:
        self._put(job)

    def _put(self, job) -> None:
        if self.error:
            raise self.error
        self.jobs.append(job)
