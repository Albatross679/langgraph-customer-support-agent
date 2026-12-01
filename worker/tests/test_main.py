import os

from arq.worker import get_kwargs

os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

import main  # noqa: E402
from runs.thread_lock import LOCK_TIMEOUT_SECONDS  # noqa: E402


def test_worker_settings_register_every_job():
    settings = get_kwargs(main.WorkerSettings)
    assert [f.__name__ for f in settings["functions"]] == [
        "run_agent_job",
        "resume_agent_job",
        "recover_agent_job",
    ]
    assert settings["cron_jobs"][0].name == "cron:recover_unfinished_runs_job"


def test_thread_lock_outlives_the_job_timeout():
    assert LOCK_TIMEOUT_SECONDS > main.WorkerSettings.job_timeout
