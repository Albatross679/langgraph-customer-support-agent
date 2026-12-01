from typing import Literal

from pydantic import BaseModel, Field


class HealthStatus(BaseModel):
    status: Literal["ok", "ready"] = Field(
        description="ok when the process answers, ready when PostgreSQL and Redis also answer"
    )
