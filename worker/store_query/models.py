import json
from typing import Any

from pydantic import BaseModel, Field


class QueryResult(BaseModel):
    sql: str = Field(description="The SELECT the model wrote, before any customer scoping")
    rows: list[dict[str, Any]] = Field(
        description="Result rows. Columns depend on the query, so each row is a plain mapping"
    )

    def rows_json(self) -> str:
        return json.dumps(self.rows, default=str)
