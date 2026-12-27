"""Backorders and brokerage requests."""

from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from nameai_mcp.api import account as api
from nameai_mcp.cleaning import clean_rows
from nameai_mcp.schemas.inputs import Cents, Domain, Id, Page
from nameai_mcp.schemas.outputs import (
    Backorder,
    BackorderPage,
    BackorderResult,
    BrokeragePage,
    BrokerageRequest,
    BrokerageResult,
)
from nameai_mcp.tools.annotations import DESTRUCTIVE, READ, WRITE

BackorderStatus = Literal["pending", "reviewing", "fulfilled", "rejected", "cancelled", "expired"]


async def list_backorders(status: BackorderStatus | None = None, page: Page = 1) -> BackorderPage:
    """List the user's backorders: registered domains they asked name.ai to try to get. Newest first."""
    data = await api.backorders(status, page)
    return BackorderPage(
        backorders=clean_rows(data.get("data"), Backorder, key="id"),
        page=data.get("page") or page,
        total=data.get("total"),
        has_more=bool(data.get("has_more")),
    )


async def create_backorder(
    domain: Domain,
    max_budget_cents: Annotated[int | None, Field(gt=0, description="Most the user would pay, in US cents.")] = None,
    notes: Annotated[str | None, Field(max_length=2000)] = None,
) -> BackorderResult:
    """Ask name.ai to try to get a domain that is already registered. Nothing is charged now.

    This starts work by the name.ai team, so confirm the domain with the user first.
    """
    return BackorderResult.model_validate(await api.backorder_create(domain, max_budget_cents, notes))


async def cancel_backorder(backorder_id: Id) -> BackorderResult:
    """Cancel a backorder. backorder_id comes from list_backorders."""
    return BackorderResult.model_validate(await api.backorder_cancel(backorder_id))


async def list_brokerage_requests(page: Page = 1) -> BrokeragePage:
    """List the user's brokerage requests: domains a name.ai broker is asked to buy from the owner. Newest first."""
    data = await api.brokerage(page)
    return BrokeragePage(
        requests=clean_rows(data.get("data"), BrokerageRequest, key="id"),
        page=data.get("page") or page,
        total=data.get("total"),
        has_more=bool(data.get("has_more")),
    )


async def get_brokerage_request(request_id: Id) -> BrokerageResult:
    """Show one brokerage request and its status."""
    return BrokerageResult.model_validate(await api.brokerage_get(request_id))


async def create_brokerage_request(domain: Domain, offer_price_cents: Cents) -> BrokerageResult:
    """Ask a name.ai broker to approach a domain's owner with the user's offer.

    A person starts work on this, so confirm the domain and the offer with the user first. If the answer has
    pay_url, a fee is due and the user pays it there on name.ai. It cannot be paid through this connection.
    """
    return BrokerageResult.model_validate(await api.brokerage_create(domain, offer_price_cents))


def register(mcp: MCPServer) -> None:
    mcp.tool(title="List backorders", annotations=READ)(list_backorders)
    mcp.tool(title="Create backorder", annotations=WRITE)(create_backorder)
    mcp.tool(title="Cancel backorder", annotations=DESTRUCTIVE)(cancel_backorder)
    mcp.tool(title="List brokerage requests", annotations=READ)(list_brokerage_requests)
    mcp.tool(title="Brokerage request details", annotations=READ)(get_brokerage_request)
    mcp.tool(title="Create brokerage request", annotations=WRITE)(create_brokerage_request)
