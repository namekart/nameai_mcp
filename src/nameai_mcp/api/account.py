"""One function per endpoint of the name.ai user API (https://name.ai/developers/api-keys)."""

from __future__ import annotations

from typing import Any

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from nameai_mcp.api.client import request
from nameai_mcp.api.errors import NameAIAPIError

_V1 = "/api/v1"
_AFTERMARKET = f"{_V1}/aftermarket"
# A purchase waits for the registrar, once per name.
_BUY_TIMEOUT = httpx.Timeout(connect=10.0, read=170.0, write=10.0, pool=10.0)


def _set(**values: Any) -> dict[str, Any]:
    return {k: v for k, v in values.items() if v is not None}


async def me() -> dict:
    return await request("GET", f"{_V1}/me")


# Catalogue
async def offers(**filters: Any) -> dict:
    params = _set(**filters)
    if "has_traffic" in params:
        params["has_traffic"] = "true" if params["has_traffic"] else "false"
    return await request("GET", f"{_AFTERMARKET}/offers", params=params)


async def offer(domain: str, live: bool) -> dict:
    return await request("GET", f"{_AFTERMARKET}/offers/{domain}", params={"live": "true"} if live else None)


# Cart
async def cart() -> dict:
    return await request("GET", f"{_AFTERMARKET}/cart")


async def cart_add(domain: str, expected_price_cents: int) -> dict:
    body = {"domain": domain, "expected_price_cents": expected_price_cents}
    return await request("POST", f"{_AFTERMARKET}/cart/items", body=body)


async def cart_remove(cart_item_id: str) -> dict:
    return await request("DELETE", f"{_AFTERMARKET}/cart/items/{cart_item_id}")


# Orders
async def _buy(body: dict[str, Any], idempotency_key: str) -> dict:
    try:
        return await request(
            "POST",
            f"{_AFTERMARKET}/orders",
            body=body,
            headers={"idempotency-key": idempotency_key},
            timeout=_BUY_TIMEOUT,
        )
    except ToolError as exc:
        # A clear answer from name.ai (refused, refunded, paused) is final. A server or gateway error is not.
        if isinstance(exc, NameAIAPIError) and (exc.status_code < 500 or (exc.status_code == 503 and exc.code)):
            raise
        raise ToolError(
            "name.ai did not confirm this purchase. It may have gone through. To find out safely, call this "
            f'tool again with exactly the same arguments and idempotency_key "{idempotency_key}": it will not charge twice.'
        ) from exc


async def buy_domain(domain: str, expected_price_cents: int, idempotency_key: str) -> dict:
    return await _buy({"domain": domain, "expected_price_cents": expected_price_cents}, idempotency_key)


async def buy_cart(cart_item_ids: list[str], idempotency_key: str) -> dict:
    return await _buy({"cart": True, "cart_item_ids": cart_item_ids}, idempotency_key)


async def domain_status(domain: str) -> dict:
    return await request("GET", f"{_V1}/domain-status/{domain}")


async def order(order_id: str) -> dict:
    return await request("GET", f"{_AFTERMARKET}/orders/{order_id}")


# Backorders
async def backorders(status: str | None, page: int) -> dict:
    return await request("GET", f"{_V1}/backorders", params=_set(status=status, page=page))


async def backorder_create(domain: str, max_budget_cents: int | None, notes: str | None) -> dict:
    body = _set(domain=domain, max_budget_cents=max_budget_cents, notes=notes)
    return await request("POST", f"{_V1}/backorders", body=body)


async def backorder_cancel(backorder_id: str) -> dict:
    return await request("POST", f"{_V1}/backorders/{backorder_id}/cancel")


# Brokerage
async def brokerage(page: int) -> dict:
    return await request("GET", f"{_V1}/brokerage", params={"page": page})


async def brokerage_get(request_id: str) -> dict:
    return await request("GET", f"{_V1}/brokerage/{request_id}")


async def brokerage_create(domain: str, offer_price_cents: int) -> dict:
    return await request("POST", f"{_V1}/brokerage", body={"domain": domain, "offer_price_cents": offer_price_cents})


# Listings and sales
async def listings(status: str | None, limit: int, cursor: str | None) -> dict:
    return await request("GET", f"{_V1}/seller/listings", params=_set(status=status, limit=limit, cursor=cursor))


async def listing(domain: str) -> dict:
    return await request("GET", f"{_V1}/seller/listings/{domain}")


async def listing_update(domain: str, **changes: Any) -> dict:
    return await request("PATCH", f"{_V1}/seller/listings/{domain}", body=_set(**changes))


async def listing_delist(domain: str) -> dict:
    return await request("POST", f"{_V1}/seller/listings/{domain}/delist")


async def listing_relist(domain: str, offers_enabled: bool) -> dict:
    return await request("POST", f"{_V1}/seller/listings/{domain}/relist", body={"offers_enabled": offers_enabled})


async def sales(since: str | None, limit: int, cursor: str | None) -> dict:
    return await request("GET", f"{_V1}/seller/sales", params=_set(since=since, limit=limit, cursor=cursor))
