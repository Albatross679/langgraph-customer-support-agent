import math
from datetime import UTC, datetime
from typing import Literal

from runs.models import Run

ANONYMOUS_THREAD_OWNER = "anonymous"
PREVIEW_LENGTH = 200


def thread_owner(customer_id: int | None) -> str:
    return ANONYMOUS_THREAD_OWNER if customer_id is None else f"customer:{customer_id}"


def thread_problem(
    recorded_owner: str | None, owner: str
) -> Literal["no owner", "other owner"] | None:
    if recorded_owner is None:
        return "no owner"
    if recorded_owner != owner:
        return "other owner"
    return None


def daily_run_key(now: datetime) -> str:
    return f"daily:runs:{now.astimezone(UTC).date().isoformat()}"


def seconds_until_next_utc_day(now: datetime) -> int:
    utc_now = now.astimezone(UTC)
    midnight = utc_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, math.ceil(midnight.timestamp() + 86_400 - utc_now.timestamp()))


def message_preview(message: str) -> str:
    return " ".join(message.split())[:PREVIEW_LENGTH]


def project_action_answer(run: Run, refund_outcome: str | None) -> Run:
    """Show the committed refund outcome as the answer of a completed refund run.

    Older releases let a model rewrite the outcome. The stored answer stays unchanged as evidence.
    """
    if (
        refund_outcome
        and run.status == "completed"
        and run.route is not None
        and run.route.handler == "refund"
    ):
        return run.model_copy(update={"answer": refund_outcome})
    return run
