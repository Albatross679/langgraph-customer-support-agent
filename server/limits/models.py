from pydantic import BaseModel, Field


class DailyRunLimit(BaseModel):
    daily_run_limit: int = Field(
        ge=0, description="Runs accepted per UTC day across all users. 0 turns the limit off"
    )
