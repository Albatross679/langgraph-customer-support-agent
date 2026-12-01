"""Model classes copied between server/ and worker/ must stay identical."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from stack import ROOT

SHARED = [
    "Extraction",
    "RouteDecision",
    "RefundProposal",
    "RunStatus",
    "Run",
    "RunAgentJob",
    "ResumeAgentJob",
]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def models(monkeypatch_module):
    # server/runs/models.py imports customers.models, so load the server's copy under that name.
    customers = load(ROOT / "server" / "customers" / "models.py", "customers.models")
    monkeypatch_module.setitem(sys.modules, "customers", ModuleType("customers"))
    monkeypatch_module.setitem(sys.modules, "customers.models", customers)
    return (
        load(ROOT / "server" / "runs" / "models.py", "server_runs_models"),
        load(ROOT / "worker" / "runs" / "models.py", "worker_runs_models"),
    )


@pytest.fixture(scope="module")
def monkeypatch_module():
    patch = pytest.MonkeyPatch()
    yield patch
    patch.undo()


@pytest.mark.parametrize("name", SHARED)
def test_server_and_worker_copies_match(models, name):
    server, worker = models
    assert getattr(server, name).model_json_schema() == getattr(worker, name).model_json_schema()
