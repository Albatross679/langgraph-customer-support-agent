from runs.models import Extraction
from utils import strict_json_schema


def test_strict_json_schema_requires_every_property():
    schema = strict_json_schema(Extraction)
    assert schema["required"] == list(schema["properties"])
    assert schema["additionalProperties"] is False
    assert all("default" not in value for value in schema["properties"].values())
    assert schema["properties"]["order_number"]["description"] == "Store order number, if present"
