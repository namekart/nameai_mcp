"""HTTP calls to name.ai. Everything that talks to the backend goes through here."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

import httpx
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError

from nameai_mcp import config
from nameai_mcp.api.errors import from_response

log = logging.getLogger("nameai_mcp.api")

TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)
_RETRY_STATUS = {502, 503, 504}
_http: httpx.AsyncClient | None = None


def http() -> httpx.AsyncClient:
    """One pooled client for the process."""
    global _http
    if _http is None or _http.is_closed:
        _http = httpx.AsyncClient(
            base_url=config.API_BASE_URL,
            timeout=TIMEOUT,
            headers={"user-agent": "nameai-mcp/2.0 (+https://name.ai)"},
        )
    return _http


async def close() -> None:
    if _http is not None:
        await _http.aclose()


def user_token() -> str:
    access = get_access_token()
    if access is None:  # the bearer middleware refuses such a call before a tool runs
        raise ToolError("Not signed in to name.ai.")
    return access.token


def user_id() -> str:
    access = get_access_token()
    return (access.subject if access else None) or "-"


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    return {"authorization": f"Bearer {user_token()}", "x-nameai-mcp-key": config.SERVER_KEY, **(extra or {})}


async def request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    retry: bool = True,
) -> Any:
    """Call name.ai as the signed-in user. Reads are retried once unless `retry` is false; a write never is."""
    kwargs = {"params": params, "json": body, "headers": _headers(headers), "timeout": timeout or TIMEOUT}
    attempts = 2 if method == "GET" and retry else 1
    for attempt in range(1, attempts + 1):
        started = time.monotonic()
        try:
            resp = await http().request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            log.warning("%s %s failed: %s (attempt %d)", method, path, type(exc).__name__, attempt)
            if attempt < attempts:
                await asyncio.sleep(0.5)
                continue
            if method == "GET":
                raise ToolError("name.ai did not answer. Try again in a moment.") from exc
            raise ToolError(
                "name.ai did not answer in time, so it is not known whether this went through. "
                "Check the current state before trying again."
            ) from exc
        log.info("%s %s -> %d in %d ms", method, path, resp.status_code, (time.monotonic() - started) * 1000)
        if resp.status_code in _RETRY_STATUS and attempt < attempts:
            await asyncio.sleep(0.5)
            continue
        if resp.is_error:
            raise from_response(resp)
        try:
            return resp.json()
        except ValueError as exc:
            raise ToolError("name.ai sent an answer that could not be read.") from exc
    raise AssertionError("unreachable")


async def post_ndjson_rows(path: str, body: dict[str, Any]) -> list[dict[str, Any]]:
    """POST to an NDJSON-streaming endpoint and collect every `row` event."""
    rows: list[dict[str, Any]] = []
    try:
        async with http().stream("POST", path, json=body, headers=_headers()) as resp:
            if resp.is_error:
                await resp.aread()
                raise from_response(resp)
            async for line in resp.aiter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if event.get("kind") == "row":
                    rows.append({k: v for k, v in event.items() if k != "kind"})
    except (httpx.HTTPError, ValueError) as exc:
        raise ToolError("Domain search did not answer. Try again in a moment.") from exc
    return rows
