"""Closeout domains that can be bought from the wallet."""

from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from nameai_mcp.api import account as api
from nameai_mcp.cleaning import clean_rows
from nameai_mcp.schemas.inputs import Cents, Cursor, Domain, Tld
from nameai_mcp.schemas.outputs import Offer, OfferDetail, OfferPage
from nameai_mcp.tools.annotations import READ

Sort = Literal[
    "age", "age-asc", "ending", "ending-desc", "price-asc", "price-desc",
    "backlinks", "backlinks-asc", "traffic", "traffic-asc",
]  # fmt: skip


async def search_catalogue(
    query: Annotated[str | None, Field(description="Text the domain name contains.", max_length=100)] = None,
    tlds: Annotated[list[Tld] | None, Field(description='Only these TLDs, e.g. ["com", "net"].')] = None,
    max_price_cents: Cents | None = None,
    min_age: Annotated[int | None, Field(ge=0, description="Lowest age in years.")] = None,
    min_backlinks: Annotated[int | None, Field(ge=0)] = None,
    has_traffic: bool | None = None,
    sort: Sort | None = None,
    limit: Annotated[int, Field(ge=1, le=100)] = 25,
    cursor: Cursor = None,
) -> OfferPage:
    """Search the name.ai closeout catalogue: aged, expiring domains the user can buy now from their wallet with buy_domain.

    Prices are in US cents. For premium names sold by owners use search_premium_domains instead.
    """
    data = await api.offers(
        q=query,
        tld=[t.lstrip(".").lower() for t in tlds] if tlds else None,
        max_price_cents=max_price_cents,
        min_age=min_age,
        min_backlinks=min_backlinks,
        has_traffic=has_traffic,
        sort=sort,
        limit=limit,
        cursor=cursor,
    )
    return OfferPage(
        offers=clean_rows(data.get("offers"), Offer, key="domain"),
        next_cursor=data.get("next_cursor"),
        has_more=bool(data.get("has_more")),
        cursor_expired=bool(data.get("cursor_expired")),
    )


async def get_catalogue_domain(
    domain: Domain,
    live: Annotated[bool, Field(description="Also check with the supplier that it can still be bought.")] = False,
) -> OfferDetail:
    """Show one catalogue domain with its current price. Use live=true just before buying."""
    return OfferDetail.model_validate(await api.offer(domain, live))


def register(mcp: MCPServer) -> None:
    mcp.tool(title="Search closeout domains", annotations=READ)(search_catalogue)
    mcp.tool(title="Closeout domain details", annotations=READ)(get_catalogue_domain)
