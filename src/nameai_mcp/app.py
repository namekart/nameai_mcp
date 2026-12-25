"""The web app: /mcp (sign-in required), /health, and the public discovery documents."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from mcp.server.transport_security import TransportSecuritySettings

from nameai_mcp import config
from nameai_mcp.api import client
from nameai_mcp.auth import scopes
from nameai_mcp.server import VERSION, mcp

if not config.SERVER_KEY:
    # Without it no token can be checked. Better a failed deploy than a server that refuses everyone.
    raise RuntimeError("OAUTH_INTROSPECTION_SECRET is not set")

_LOCAL_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]

# Stateless: any instance can answer any request, and a deploy drops no sessions.
mcp_app = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=_LOCAL_HOSTS + config.ALLOWED_HOSTS,
        allowed_origins=[f"http://{h}" for h in _LOCAL_HOSTS] + [f"https://{h}" for h in config.ALLOWED_HOSTS],
    ),
)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with mcp_app.router.lifespan_context(app):
        yield
    await client.close()


app = FastAPI(lifespan=_lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/.well-known/oauth-protected-resource")
def oauth_protected_resource() -> dict:
    """The SDK serves this at .../oauth-protected-resource/mcp (RFC 9728); some clients only look here."""
    return {
        "resource": config.MCP_ENDPOINT,
        "authorization_servers": [config.API_BASE_URL],
        "scopes_supported": scopes.SUPPORTED,
        "bearer_methods_supported": ["header"],
        "resource_documentation": f"{config.API_BASE_URL}/auth.md",
    }


_DESCRIPTION = (
    "Find, buy and sell domain names on name.ai: search, WHOIS and TLD prices, closeout cart and orders, "
    "backorders, brokerage requests, your listings and sales. Sign in with your name.ai account (OAuth)."
)
_AUTH = {
    "type": "oauth2.1",
    "authorization_server_metadata": f"{config.API_BASE_URL}/.well-known/oauth-authorization-server",
    "docs": f"{config.API_BASE_URL}/AUTH.md",
    "optional": False,
}


@app.get("/.well-known/mcp")
@app.get("/.well-known/mcp.json")
def mcp_manifest() -> dict:
    """Same document as name.ai/.well-known/mcp.json, for clients that start from this host."""
    return {
        "mcpUrl": config.MCP_ENDPOINT,
        "servers": [
            {
                "name": "name.ai",
                "url": config.MCP_ENDPOINT,
                "transport": "streamable-http",
                "description": _DESCRIPTION,
            }
        ],
        "mcpServers": {"name-ai": {"type": "http", "url": config.MCP_ENDPOINT, "description": _DESCRIPTION}},
        "openapi": f"{config.API_BASE_URL}/openapi.json",
        "auth": _AUTH,
    }


@app.get("/.well-known/mcp/server-card.json")
async def mcp_server_card() -> dict:
    # From the live registry, so the card always matches tools/list.
    tools = [
        {
            "name": t.name,
            "description": (t.description or "").strip().split("\n\n")[0],
            "inputSchema": t.input_schema,
            "outputSchema": t.output_schema,
            **({"annotations": t.annotations.model_dump(exclude_none=True)} if t.annotations else {}),
        }
        for t in await mcp.list_tools()
    ]
    return {
        "name": "name-ai",
        "displayName": "Name.ai MCP Server",
        "description": _DESCRIPTION,
        "version": VERSION,
        "serverUrl": config.MCP_ENDPOINT,
        "url": config.MCP_ENDPOINT,
        "transport": "streamable-http",
        "protocolVersion": "2025-06-18",
        "icon": f"{config.API_BASE_URL}/logo.png",
        "iconUrl": f"{config.API_BASE_URL}/logo.png",
        "publisher": {"name": "Name.ai", "url": config.API_BASE_URL},
        "homepage": f"{config.API_BASE_URL}/developers",
        "repository": "https://github.com/namekart/nameai_mcp",
        "registry": {
            "name": "ai.name/nameai-mcp",
            "url": "https://registry.modelcontextprotocol.io/v0/servers?search=ai.name/nameai-mcp",
        },
        "auth": {
            **_AUTH,
            "protected_resource_metadata": f"{config.PUBLIC_URL}/.well-known/oauth-protected-resource",
        },
        "tools": tools,
    }


app.mount("/", mcp_app)
