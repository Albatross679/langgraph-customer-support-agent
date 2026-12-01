from typing import TypeVar

from langchain_openrouter import ChatOpenRouter
from pydantic import BaseModel

from utils import strict_json_schema

SchemaT = TypeVar("SchemaT", bound=BaseModel)


# infrastructure: the chat model on OpenRouter
class ChatClient:
    def __init__(self, model: ChatOpenRouter):
        self.model = model

    async def structured(self, schema: type[SchemaT], system: str, user: str) -> SchemaT:
        runnable = self.model.with_structured_output(
            strict_json_schema(schema), method="json_schema", strict=True
        )
        result = await runnable.ainvoke([("system", system), ("user", user)])
        return schema.model_validate(result)

    async def generate(self, system: str, user: str) -> str:
        message = await self.model.ainvoke([("system", system), ("user", user)])
        return message.text
