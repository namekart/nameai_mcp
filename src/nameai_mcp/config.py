"""Settings, read once from the environment."""

from __future__ import annotations

import os
from urllib.parse import urlparse

API_BASE_URL = os.environ.get("NAMEAI_API_BASE_URL", "https://name.ai").rstrip("/")
PUBLIC_URL = os.environ.get("MCP_PUBLIC_URL", "https://mcp.name.ai").rstrip("/")
MCP_ENDPOINT = f"{PUBLIC_URL}/mcp"
# Hostnames this server answers to: its own, plus any extra ones.
ALLOWED_HOSTS = [
    urlparse(PUBLIC_URL).netloc,
    *(h.strip() for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()),
]

# Shared with name.ai. It proves a request comes from this server; name.ai refuses user tokens without it.
SERVER_KEY = os.environ.get("OAUTH_INTROSPECTION_SECRET", "")
