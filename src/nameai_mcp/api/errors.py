"""name.ai error responses -> one readable sentence for the model.

A ToolError, so the SDK passes the text on instead of a bare "Error executing tool".
"""

from __future__ import annotations

import json
from typing import Any

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from nameai_mcp.auth.scopes import AREAS


class NameAIAPIError(ToolError):
    def __init__(self, status_code: int, message: str, code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def _parse(resp: httpx.Response) -> tuple[str | None, str | None, dict[str, Any]]:
    """{"error": {"code", "message", ...}}, {"error": "message", "code", ...}, or an order body with "message"."""
    try:
        body = resp.json()
    except ValueError:
        return None, None, {}
    if not isinstance(body, dict):
        return None, None, {}
    err = body.get("error")
    fields = dict(err) if isinstance(err, dict) else {**body, "message": err or body.get("message")}
    fields.pop("error", None)
    message, code = fields.pop("message", None), fields.pop("code", None)
    return (message if isinstance(message, str) else None), (str(code) if code else None), fields


def from_response(resp: httpx.Response) -> NameAIAPIError:
    message, code, extra = _parse(resp)
    parts = [message or f"name.ai answered with HTTP {resp.status_code}."]
    scope = extra.pop("required_scope", None)
    if scope in AREAS:
        area, level = AREAS[scope]
        parts = [f"This connection does not have {level} access to {area}. Ask the user to reconnect name.ai and approve it."]
    elif resp.status_code == 401:
        parts.append("Ask the user to reconnect name.ai.")
    if code == "kyc_required":
        parts.append("The user does this on the name.ai website, by placing a backorder there. Then try again.")
    if resp.status_code == 429 and resp.headers.get("retry-after"):
        parts.append(f"Try again in {resp.headers['retry-after']} seconds.")
    if code:
        parts.append(f"(code: {code})")
    # Price now, wallet shortfall, add_funds_url, order_id: what the model needs for the next step.
    details = {k: v for k, v in extra.items() if v is not None}
    if details:
        parts.append(f"Details: {json.dumps(details)}")
    return NameAIAPIError(resp.status_code, " ".join(parts), code)
