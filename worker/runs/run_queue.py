from arq.connections import ArqRedis

from runs.models import RecoverAgentJob


# infrastructure: puts recovery jobs on the ARQ queue in Redis
class RunQueue:
    def __init__(self, redis: ArqRedis):
        self.redis = redis

    async def enqueue_recovery(self, job: RecoverAgentJob) -> None:
        await self.redis.enqueue_job(
            "recover_agent_job", job.model_dump(), _job_id=f"{job.run_id}:recovery"
        )
