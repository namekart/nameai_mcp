"""Checks bearer tokens with name.ai (RFC 7662 introspection)."""

from __future__ import annotations

import hashlib
import time

from mcp.server.auth.provider import AccessToken

from nameai_mcp import config
from nameai_mcp.api import client

# Every JSON-RPC POST is checked, so good answers are kept briefly. name.ai checks the token again
# on every API call, so a revoked token gets no data in that minute.
_CACHE_TTL_SEC = 60
_CACHE_MAX = 10_000
_cache: dict[str, tuple[float, AccessToken]] = {}


class NameAITokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        key = hashlib.sha256(token.encode()).hexdigest()
        now = time.time()
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
        _cache.pop(key, None)

        # An outage raises (HTTP 500 to the client). Answering "invalid token" instead would sign everyone out.
        resp = await client.http().post(
            "/api/oauth/introspect", headers={"authorization": f"Bearer {config.SERVER_KEY}"}, data={"token": token}
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("active"):
            return None

        access = AccessToken(
            token=token,
            client_id=str(data.get("client_id") or ""),
            scopes=str(data.get("scope") or "").split(),
            expires_at=data.get("exp"),
            resource=data.get("aud"),  # the SDK refuses a token issued for another server
            subject=data.get("sub"),
        )
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[key] = (min(now + _CACHE_TTL_SEC, float(access.expires_at or now)), access)
        return access


def reset_cache() -> None:
    """Tests only."""
    _cache.clear()
