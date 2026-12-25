"""Runs the real web app against a fake name.ai that records every request it gets."""

import json
import os
import time

os.environ.update(
    OAUTH_INTROSPECTION_SECRET="test-server-key",
    NAMEAI_API_BASE_URL="https://name.ai",
    MCP_PUBLIC_URL="https://mcp.name.ai",
    MCP_ALLOWED_HOSTS="mcp.name.ai",
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from nameai_mcp import config, limits  # noqa: E402
from nameai_mcp.api import client as api_client  # noqa: E402
from nameai_mcp.app import app  # noqa: E402
from nameai_mcp.auth import scopes, verifier  # noqa: E402

TOKEN = "user-token"


class FakeNameAI:
    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.answers: dict[tuple[str, str], list] = {}
        self.introspection = {
            "active": True,
            "client_id": "client-1",
            "scope": " ".join(scopes.SUPPORTED),
            "sub": "user-1",
            "aud": config.MCP_ENDPOINT,
            "exp": int(time.time()) + 1800,
        }
        self.on("POST", "/api/internal/mcp-usage/consume", {"allowed": True})

    def on(self, method, path, *answers):
        """Answers are used in order and the last one repeats. dict = 200, tuple = (status, body[, headers])."""
        self.answers[(method, path)] = list(answers)

    def calls(self, method, path):
        return [r for r in self.requests if r.method == method and r.url.path == path]

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/api/oauth/introspect":
            answer = self.introspection
        else:
            queue = self.answers.get((request.method, request.url.path))
            if not queue:
                return httpx.Response(404, json={"error": {"code": "not_found", "message": "Not found"}})
            answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx.Response):
            return answer
        status, body, headers = (*answer, {})[:3] if isinstance(answer, tuple) else (200, answer, {})
        return httpx.Response(status, json=body, headers=headers)


@pytest.fixture(scope="session")
def web():
    with TestClient(app, base_url="https://mcp.name.ai", raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def nameai(monkeypatch):
    fake = FakeNameAI()
    http = httpx.AsyncClient(transport=httpx.MockTransport(fake.handle), base_url=config.API_BASE_URL)
    monkeypatch.setattr(api_client, "_http", http)

    async def no_wait(_):
        return None

    monkeypatch.setattr(api_client.asyncio, "sleep", no_wait)
    verifier.reset_cache()
    limits.reset()
    return fake


@pytest.fixture
def rpc(web, nameai):
    def send(method, params=None, token=TOKEN, **headers):
        head = {"accept": "application/json", "mcp-protocol-version": "2025-06-18", **headers}
        if token:
            head["authorization"] = f"Bearer {token}"
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
        return web.post("/mcp", json=body, headers=head)

    return send


@pytest.fixture
def call(rpc):
    """Call a tool. Returns (is_error, structured result or error text)."""

    def run(name, **arguments):
        resp = rpc("tools/call", {"name": name, "arguments": arguments})
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        assert "result" in payload, json.dumps(payload)
        result = payload["result"]
        if result.get("isError"):
            return True, result["content"][0]["text"]
        return False, result["structuredContent"]

    return run
