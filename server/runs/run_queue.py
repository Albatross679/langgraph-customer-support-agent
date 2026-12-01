from arq.connections import ArqRedis

from runs.models import ResumeAgentJob, RunAgentJob


# infrastructure: the only class in server/ that knows the job queue is ARQ in Redis
class RunQueue:
    def __init__(self, redis: ArqRedis):
        self.redis = redis

    async def enqueue_run(self, job: RunAgentJob) -> None:
        # The run id is the job id, so a repeated enqueue of the same run is ignored.
        await self.redis.enqueue_job("run_agent_job", job.model_dump(), _job_id=job.run_id)

    async def enqueue_resume(self, job: ResumeAgentJob) -> None:
        await self.redis.enqueue_job(
            "resume_agent_job", job.model_dump(), _job_id=f"{job.run_id}:decision"
        )
