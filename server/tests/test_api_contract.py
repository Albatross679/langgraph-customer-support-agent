"""frontend/api-contract.json must describe exactly the bodies the server reads and returns."""

import json
from datetime import datetime
from pathlib import Path
from types import NoneType, UnionType
from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel

from customers.models import (
    Customer,
    CustomerIdentificationRequest,
    CustomerIdentificationResponse,
    CustomerIdentity,
    CustomerInput,
    CustomerList,
    CustomerOrder,
    CustomerOrderList,
    RefundProgress,
)
from limits.models import DailyRunLimit
from orders.models import Order, OrderInput, OrderList
from products.models import Product, ProductInput, ProductList
from runs.models import (
    DecisionRequest,
    Extraction,
    RefundProposal,
    RouteDecision,
    RunCreated,
    RunList,
    RunRequest,
    RunState,
    RunStatus,
)

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "frontend" / "api-contract.json"
CONTRACT_MODEL_NAMES = {
    CustomerIdentity: "CustomerIdentity",
    CustomerIdentificationRequest: "CustomerIdentificationRequest",
    CustomerIdentificationResponse: "CustomerIdentificationResponse",
    CustomerOrder: "CustomerOrder",
    CustomerOrderList: "CustomerOrderList",
    Extraction: "StructuredExtraction",
    RouteDecision: "SupportRoute",
    RefundProposal: "ProposedRefund",
    RunStatus: "SupportRun",
    RunRequest: "CreateRunRequest",
    RunCreated: "CreateRunResponse",
    DecisionRequest: "DecisionRequest",
    DailyRunLimit: "DailyRunLimit",
    RunList: "RunListResponse",
    CustomerInput: "CustomerInput",
    Customer: "Customer",
    CustomerList: "CustomerListResponse",
    ProductInput: "ProductInput",
    Product: "Product",
    ProductList: "ProductListResponse",
    OrderInput: "OrderInput",
    Order: "Order",
    OrderList: "OrderListResponse",
}


def contract_type(annotation: Any) -> Any:
    if annotation is RunState:
        return {"ref": "RunStatus"}
    if annotation is RefundProgress:
        return {"ref": "RefundProgress"}
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if origin is Literal:
        return {"enum": list(arguments)}
    if origin is UnionType:
        non_null = [argument for argument in arguments if argument is not NoneType]
        assert len(non_null) == 1 and len(arguments) == 2
        return {"nullable": contract_type(non_null[0])}
    if origin is list:
        return {"array": contract_type(arguments[0])}
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return {"ref": CONTRACT_MODEL_NAMES[annotation]}
    return {str: "string", int: "integer", datetime: "string"}[annotation]


def contract_model(model: type[BaseModel]) -> dict[str, Any]:
    return {
        "properties": {
            name: contract_type(field.annotation) for name, field in model.model_fields.items()
        },
        "required": [name for name, field in model.model_fields.items() if field.is_required()],
    }


def test_api_contract_matches_server_models():
    contract = json.loads(CONTRACT_PATH.read_text())
    expected_types = {
        "RunStatus": {"enum": list(get_args(RunState.__value__))},
        "RefundProgress": {"enum": list(get_args(RefundProgress.__value__))},
        **{name: contract_model(model) for model, name in CONTRACT_MODEL_NAMES.items()},
    }
    assert contract["types"] == expected_types
