"""ChatClient against a local HTTP server that answers like OpenRouter's chat completions."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from langchain_openrouter import ChatOpenRouter

from runs.chat_client import ChatClient
from runs.models import RouteDecision


class FakeOpenRouter(BaseHTTPRequestHandler):
    requests: list[dict] = []

    def do_POST(self):  # noqa: N802 - name required by BaseHTTPRequestHandler
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        FakeOpenRouter.requests.append(body)
        if body.get("response_format"):
            content = json.dumps({"lane": "returns", "handler": "rag", "rationale": "policy"})
        else:
            content = "Plain answer"
        reply = json.dumps(
            {
                "id": "gen-1",
                "object": "chat.completion",
                "created": 0,
                "model": body["model"],
                "system_fingerprint": None,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
        ).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):
        pass


@pytest.fixture
def chat_client():
    server = HTTPServer(("127.0.0.1", 0), FakeOpenRouter)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    FakeOpenRouter.requests = []
    model = ChatOpenRouter(
        model="openai/gpt-4.1-mini",
        api_key="test-key",
        base_url=f"http://127.0.0.1:{server.server_port}",
        temperature=0,
        max_tokens=1024,
        max_retries=0,
    )
    yield ChatClient(model)
    server.shutdown()


async def test_structured_sends_a_strict_schema_and_parses_the_reply(chat_client):
    decision = await chat_client.structured(RouteDecision, "system text", "user text")
    assert decision == RouteDecision(lane="returns", handler="rag", rationale="policy")
    request = FakeOpenRouter.requests[0]
    schema = request["response_format"]["json_schema"]
    assert schema["name"] == "RouteDecision"
    assert schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert request["messages"] == [
        {"role": "system", "content": "system text"},
        {"role": "user", "content": "user text"},
    ]
    # The evaluation proxy refuses any request field outside this set.
    assert set(request) <= {
        "model",
        "messages",
        "temperature",
        "response_format",
        "max_tokens",
        "stream",
    }


async def test_generate_returns_the_text(chat_client):
    assert await chat_client.generate("system", "user") == "Plain answer"
    assert "response_format" not in FakeOpenRouter.requests[0]
