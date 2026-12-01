import os

import httpx
import pytest

from stack import API_URL


def pytest_collection_modifyitems(config, items):
    if os.environ.get("E2E_STACK") == "1":
        return
    skip = pytest.mark.skip(reason="Start the stack with e2e/compose.e2e.yaml and set E2E_STACK=1")
    for item in items:
        if "stack" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
async def api():
    async with httpx.AsyncClient(base_url=API_URL, timeout=30) as client:
        yield client
