"""Domain lookups on name.ai's public endpoints."""

from __future__ import annotations

from typing import Any

import httpx

from nameai_mcp.api.client import post_ndjson_rows, request

# For calls where name.ai waits on a registry or registrar.
_SLOW_TIMEOUT = httpx.Timeout(connect=10.0, read=45.0, write=10.0, pool=10.0)


async def search(domain: str) -> list[dict[str, Any]]:
    return await post_ndjson_rows("/api/domain/search", {"q": domain})


async def whois(domain: str) -> dict:
    return await request("POST", "/api/tools/whois", body={"domain": domain}, timeout=_SLOW_TIMEOUT)


async def tld_price(tld: str, operation: str) -> dict:
    return await request("GET", "/api/pricing/tld", params={"tld": tld, "op": operation})


async def domain_quote(domain: str, years: int) -> dict:
    # A premium check can wait on the registrar for 30 seconds before name.ai answers. Not retried: a second
    # request would add another registrar check while the first still runs, and outlast most clients.
    return await request(
        "GET",
        "/api/domain/register/quote",
        params={"domain": domain, "years": years},
        timeout=_SLOW_TIMEOUT,
        retry=False,
    )


async def tld_metadata(tld: str) -> dict:
    return await request("GET", f"/api/tlds/{tld}/metadata")


async def market_listings(params: dict[str, str | int]) -> dict:
    return await request("GET", "/api/market/listings", params=params)
