"""Per-user misuse limit on the lookup tools, counted by name.ai (mcp_usage in the main app).

name.ai skips its per-IP limits for this server, so without this nothing would limit WHOIS.
Fails closed: if the count cannot be taken, the lookup does not run.
"""

from __future__ import annotations

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from nameai_mcp import config
from nameai_mcp.api import client


async def charge(tool: str) -> None:
    try:
        resp = await client.http().post(
            "/api/internal/mcp-usage/consume",
            headers={"authorization": f"Bearer {config.SERVER_KEY}"},
            json={"tool": tool, "token": client.user_token()},
        )
        if resp.status_code == 403:  # the token was revoked while its check here was still cached
            raise ToolError("This app is no longer connected to name.ai. Ask the user to reconnect name.ai.")
        resp.raise_for_status()
        decision = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ToolError("Lookups are unavailable right now. Try again shortly.") from exc
    if not decision.get("allowed"):
        raise ToolError(decision.get("message") or "Usage limit reached.")
