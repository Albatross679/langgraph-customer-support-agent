from runs.models import RecoverAgentJob


class FakeRunQueue:
    def __init__(self):
        self.jobs: list[RecoverAgentJob] = []

    async def enqueue_recovery(self, job: RecoverAgentJob) -> None:
        self.jobs.append(job)
