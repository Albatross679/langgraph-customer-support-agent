"""API layer of the worker: each job function unpacks a queued job and calls RunActions."""

from runs.models import RecoverAgentJob, ResumeAgentJob, RunAgentJob


async def run_agent_job(ctx: dict, payload: dict) -> dict:
    job = RunAgentJob.model_validate(payload)
    update = await ctx["run_actions"].run(job)
    return update.model_dump(mode="json", exclude_unset=True)


async def resume_agent_job(ctx: dict, payload: dict) -> dict:
    job = ResumeAgentJob.model_validate(payload)
    update = await ctx["run_actions"].resume(job)
    return update.model_dump(mode="json", exclude_unset=True)


async def recover_agent_job(ctx: dict, payload: dict) -> dict:
    job = RecoverAgentJob.model_validate(payload)
    update = await ctx["run_actions"].recover(job)
    return {} if update is None else update.model_dump(mode="json", exclude_unset=True)


async def recover_unfinished_runs_job(ctx: dict) -> None:
    await ctx["run_actions"].recover_unfinished()
