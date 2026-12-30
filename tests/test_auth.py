"""Nothing on /mcp works without a name.ai token that was issued for this server."""

import httpx
import pytest

from nameai_mcp.auth import scopes

INIT = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}


@pytest.mark.parametrize("method", ["initialize", "tools/list", "tools/call", "resources/list", "ping"])
def test_no_token_is_refused_with_a_pointer_to_sign_in(rpc, nameai, method):
    resp = rpc(method, token=None)
    assert resp.status_code == 401
    challenge = resp.headers["www-authenticate"]
    assert 'resource_metadata="https://mcp.name.ai/.well-known/oauth-protected-resource/mcp"' in challenge
    assert nameai.requests == []


def test_both_metadata_paths_agree(web):
    with_path = web.get("/.well-known/oauth-protected-resource/mcp").json()
    root = web.get("/.well-known/oauth-protected-resource").json()
    assert root["resource"] == with_path["resource"] == "https://mcp.name.ai/mcp"
    # Exactly the issuer name.ai publishes: strict clients refuse to sign in over a trailing "/".
    assert with_path["authorization_servers"] == root["authorization_servers"] == ["https://name.ai"]
    assert root["scopes_supported"] == with_path["scopes_supported"] == scopes.SUPPORTED


def test_signed_in_user_can_connect(rpc):
    resp = rpc("initialize", INIT)
    assert resp.status_code == 200
    assert resp.json()["result"]["serverInfo"]["name"] == "nameai-mcp"
    assert "mcp-session-id" not in resp.headers  # stateless


@pytest.mark.parametrize("accept", ["application/json", "application/json, text/event-stream", "*/*"])
def test_accept_headers_clients_send(rpc, accept):
    assert rpc("tools/list", accept=accept).status_code == 200


def test_inactive_token(rpc, nameai):
    nameai.introspection = {"active": False}
    assert rpc("tools/list").status_code == 401


@pytest.mark.parametrize("aud", [None, "https://evil.example/mcp"])
def test_token_for_another_server_is_refused(rpc, nameai, aud):
    nameai.introspection["aud"] = aud
    assert rpc("tools/list").status_code == 401


def test_token_without_the_base_scope_is_refused(rpc, nameai):
    nameai.introspection["scope"] = "offers:read"
    assert rpc("tools/list").status_code == 403


def test_introspection_outage_is_not_a_sign_out(rpc, nameai, monkeypatch):
    def down(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(nameai, "handle", down)
    from nameai_mcp.api import client

    broken = httpx.AsyncClient(transport=httpx.MockTransport(down), base_url="https://name.ai")
    monkeypatch.setattr(client, "_http", broken)
    assert rpc("tools/list").status_code == 500


def test_token_check_is_cached_but_only_for_that_token(rpc, nameai):
    rpc("tools/list")
    rpc("tools/list")
    assert len(nameai.calls("POST", "/api/oauth/introspect")) == 1
    rpc("tools/list", token="another-token")
    assert len(nameai.calls("POST", "/api/oauth/introspect")) == 2


def test_two_users_never_share_a_token(rpc, nameai):
    nameai.on("GET", "/api/v1/me", {"user": {"id": "x"}, "token": {}})
    for token in ("token-a", "token-b"):
        rpc("tools/call", {"name": "get_account", "arguments": {}}, token=token)
    sent = [r.headers["authorization"] for r in nameai.calls("GET", "/api/v1/me")]
    assert sent == ["Bearer token-a", "Bearer token-b"]


def test_unknown_host_is_refused(rpc):
    assert rpc("tools/list", host="evil.example").status_code == 421


def test_public_pages_stay_public(web):
    assert web.get("/health").json() == {"status": "ok"}
    assert web.get("/.well-known/mcp").json() == web.get("/.well-known/mcp.json").json()
    card = web.get("/.well-known/mcp/server-card.json").json()
    assert card["auth"]["optional"] is False
    assert len(card["tools"]) == 27
