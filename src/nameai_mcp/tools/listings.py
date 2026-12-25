"""The user's own domains for sale, and their sales."""

from datetime import datetime
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from nameai_mcp.api import account as api
from nameai_mcp.cleaning import clean_rows
from nameai_mcp.schemas.inputs import Cursor, Domain
from nameai_mcp.schemas.outputs import Listing, ListingPage, ListingResult, Sale, SalePage
from nameai_mcp.tools.annotations import DESTRUCTIVE, READ, WRITE

Limit = Annotated[int, Field(ge=1, le=500)]
Dollars = Annotated[float | None, Field(gt=0, description="US dollars, not cents.")]


async def list_my_listings(
    status: Literal["all", "live", "delisted", "pending_approval", "sold"] | None = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> ListingPage:
    """List the domains the user has for sale on name.ai, with prices in US dollars and sale settings."""
    data = await api.listings(status, limit, cursor)
    return ListingPage(
        listings=clean_rows(data.get("data"), Listing, key="domain"),
        next_cursor=data.get("next_cursor"),
        has_more=bool(data.get("has_more")),
    )


async def get_my_listing(domain: Domain) -> ListingResult:
    """Show one of the user's listings."""
    return ListingResult.model_validate(await api.listing(domain))


async def update_my_listing(
    domain: Domain,
    bin_price: Dollars = None,
    floor_price: Dollars = None,
    min_offer_usd: Dollars = None,
    offers_enabled: bool | None = None,
    outright_enabled: bool | None = None,
    negotiator_enabled: bool | None = None,
    visible: bool | None = None,
) -> ListingResult:
    """Change prices or sale settings of one of the user's listings. Send only what should change.

    Prices are in US dollars. bin_price is the buy-now price: a buyer can pay it at once, so confirm it with
    the user first. floor_price is private: the lowest price the user accepts.
    """
    changes = {
        "bin_price": bin_price,
        "floor_price": floor_price,
        "min_offer_usd": min_offer_usd,
        "offers_enabled": offers_enabled,
        "outright_enabled": outright_enabled,
        "negotiator_enabled": negotiator_enabled,
        "visible": visible,
    }
    if all(v is None for v in changes.values()):
        raise ToolError("Nothing to change. Send at least one price or setting.")
    return ListingResult.model_validate(await api.listing_update(domain, **changes))


async def delist_my_listing(domain: Domain) -> ListingResult:
    """Take one of the user's domains off sale. It can be put back with relist_my_listing."""
    return ListingResult.model_validate(await api.listing_delist(domain))


async def relist_my_listing(domain: Domain, offers_enabled: bool = True) -> ListingResult:
    """Put a delisted domain back on sale at its saved prices."""
    return ListingResult.model_validate(await api.listing_relist(domain, offers_enabled))


async def list_my_sales(
    since: Annotated[datetime | None, Field(description='Only changes after this time, e.g. "2026-12-01T00:00:00Z".')] = None,
    limit: Limit = 50,
    cursor: Cursor = None,
) -> SalePage:
    """List the user's sales and refunds, oldest change first. A sale shows up again when its status changes."""
    data = await api.sales(since.isoformat() if since else None, limit, cursor)
    return SalePage(
        sales=clean_rows(data.get("data"), Sale, key="id"),
        next_cursor=data.get("next_cursor"),
        has_more=bool(data.get("has_more")),
    )


def register(mcp: MCPServer) -> None:
    mcp.tool(title="List my listings", annotations=READ)(list_my_listings)
    mcp.tool(title="My listing details", annotations=READ)(get_my_listing)
    mcp.tool(title="Update my listing", annotations=DESTRUCTIVE)(update_my_listing)
    mcp.tool(title="Take a listing off sale", annotations=DESTRUCTIVE)(delist_my_listing)
    mcp.tool(title="Put a listing back on sale", annotations=WRITE)(relist_my_listing)
    mcp.tool(title="List my sales", annotations=READ)(list_my_sales)
