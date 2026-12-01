from typing import Any

from pydantic import BaseModel


def strict_json_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Return the JSON Schema form that strict structured-output providers accept.

    Strict mode needs every property listed as required, no extra properties, and no defaults.
    """
    result = schema.model_json_schema()

    def require_all_properties(value: Any) -> None:
        if isinstance(value, dict):
            value.pop("default", None)
            if "properties" in value:
                value["required"] = list(value["properties"])
                value["additionalProperties"] = False
            for child in value.values():
                require_all_properties(child)
        elif isinstance(value, list):
            for child in value:
                require_all_properties(child)

    require_all_properties(result)
    return result
