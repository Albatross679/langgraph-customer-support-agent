from typing import Any

from runs.models import Extraction, RouteDecision, SqlPlan


class FakeChatClient:
    """The same methods as ChatClient. Returns a fixed answer per schema and records calls."""

    def __init__(self, handler: str = "rag", answer: str = "Grounded support reply"):
        self.responses: dict[type, Any] = {
            Extraction: Extraction(
                order_number="ORD-1001",
                product_title="The Last Horizon",
                media_format="4K UHD",
                issue_type="returns",
                sentiment="neutral",
            ),
            RouteDecision: RouteDecision(lane="returns", handler=handler, rationale="test route"),
            SqlPlan: SqlPlan(
                sql="SELECT COUNT(*) AS copies_sold FROM orders", explanation="count orders"
            ),
        }
        self.answer = answer
        self.calls: list[type] = []
        self.prompts: list[str] = []

    async def structured(self, schema: type, system: str, user: str) -> Any:
        self.calls.append(schema)
        return self.responses[schema]

    async def generate(self, system: str, user: str) -> str:
        self.prompts.append(user)
        return self.answer
