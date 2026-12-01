"""Labeled extract and route checks against the configured OpenRouter model. Costs money."""

import json
import os
from pathlib import Path

import pytest

from runs.logic import EXTRACT_PROMPT, ROUTE_PROMPT, route_input
from runs.models import Extraction, RouteDecision, SupportState

CASES = [
    json.loads(line)
    for line in Path(__file__).with_name("support_cases.jsonl").read_text().splitlines()
]

pytestmark = pytest.mark.eval


@pytest.fixture(scope="module")
def chat_client():
    if not os.environ.get("OPENROUTER_API_KEY"):
        pytest.skip("OPENROUTER_API_KEY is not set")
    from main import build_chat_model
    from runs.chat_client import ChatClient

    return ChatClient(build_chat_model())


async def test_extract_and_route_accuracy(chat_client):
    extract_correct = route_correct = 0
    for case in CASES:
        extraction = await chat_client.structured(Extraction, EXTRACT_PROMPT, case["message"])
        state = SupportState(run_id="eval", message=case["message"], extraction=extraction)
        route = await chat_client.structured(RouteDecision, ROUTE_PROMPT, route_input(state))
        extract_correct += extraction.issue_type == case["issue_type"]
        route_correct += route.lane == case["lane"] and route.handler == case["handler"]
    assert extract_correct / len(CASES) >= 0.75
    assert route_correct / len(CASES) >= 0.75
