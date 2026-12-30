"""Tool result types.

Extra fields pass through and most fields are optional on purpose: these results also describe writes
that already happened, and a new or missing API field must not turn a finished purchase into an error.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Result(BaseModel):
    model_config = ConfigDict(extra="allow")


class Account(Result):
    id: str | None = None
    email: str | None = None
    name: str | None = None
    permissions: list[str] = []


# Lookups
class SearchResults(Result):
    query: str
    results: list[dict[str, Any]]


class MarketListing(Result):
    domain: str
    price_usd: float | None = None
    url: str


class MarketResults(Result):
    query: dict[str, str | int]
    results: list[MarketListing]
    total: int | None = None
    has_more: bool = False
    browse_url: str


class Whois(Result):
    domain: str
    whois: Any = None


class TldPrice(Result):
    tld: str
    operation: str
    price_usd: float | None = None


class DomainQuote(Result):
    domain: str
    years: int
    sellable: bool
    premium: bool | None = None
    contact_us: bool = False
    total_usd: float | None = None
    renewal_per_year_usd: float | None = None
    renewal_estimated: bool = False
    reason: str | None = None
    allowed_countries: list[str] | None = None
    allowed_years: list[int] | None = None


class DnsRecords(Result):
    domain: str
    managed: bool | None = None
    nameservers: list[str] = []
    records: list[dict[str, Any]] = []


class TldRequirements(Result):
    tld: str
    found: bool = True
    message: str | None = None


# Catalogue
class Offer(Result):
    domain: str
    offer_id: str | None = None
    price_cents: int | None = None
    currency: str | None = None
    deadline: str | None = None
    age_years: float | None = None
    traffic_monthly: float | None = None
    backlinks: float | None = None


class OfferPage(Result):
    offers: list[Offer]
    next_cursor: str | None = None
    has_more: bool = False
    cursor_expired: bool = False


class OfferDetail(Result):
    offer: Offer
    live: dict[str, Any] | None = None


# Cart and orders: exactly what the API says.
class Cart(Result):
    items: list[dict[str, Any]] = []
    item_count: int | None = None
    buyable_count: int | None = None
    total_cents: int | None = None
    currency: str | None = None
    wallet: dict[str, Any] | None = None


class CartItem(Result):
    item: dict[str, Any]


class CartRemoval(Result):
    removed: bool | None = None
    cart_item_id: str | None = None
    domain: str | None = None


class Order(Result):
    order_id: str | None = None
    order_number: int | str | None = None
    status: str | None = None
    charged_cents: int | None = None
    currency: str | None = None
    reason: str | None = None
    message: str | None = None
    items: list[dict[str, Any]] = []


# Requests
class Backorder(Result):
    id: str
    domain: str | None = None
    status: str | None = None
    max_budget_cents: int | None = None
    currency: str | None = None
    notes: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class BackorderPage(Result):
    backorders: list[Backorder]
    page: int = 1
    total: int | None = None
    has_more: bool = False


class BackorderResult(Result):
    backorder: Backorder


class BrokerageRequest(Result):
    id: str
    domain: str | None = None
    status: str | None = None
    tier: str | None = None
    offer_price_cents: int | None = None
    fee_paid: bool | None = None
    pay_url: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class BrokeragePage(Result):
    requests: list[BrokerageRequest]
    page: int = 1
    total: int | None = None
    has_more: bool = False


class BrokerageResult(Result):
    request: BrokerageRequest
    reused: bool | None = None


# Selling
class Listing(Result):
    domain: str
    listing_id: str | None = None
    status: str | None = None
    on_sale: bool | None = None
    approved: bool | None = None
    visible: bool | None = None
    bin_price: str | float | None = None
    floor_price: str | float | None = None
    min_offer_usd: str | float | None = None
    sale_mode: str | None = None
    offers_enabled: bool | None = None
    outright_enabled: bool | None = None
    negotiator_enabled: bool | None = None
    reserved_until: str | None = None
    updated_at: str | None = None


class ListingPage(Result):
    listings: list[Listing]
    next_cursor: str | None = None
    has_more: bool = False


class ListingResult(Result):
    listing: Listing
    outcome: str | None = None
    changed: list[str] | None = None


class Sale(Result):
    id: str
    type: str | None = None
    occurred_at: str | None = None
    sale_id: str | None = None
    domain: str | None = None
    price: str | float | None = None
    currency: str | None = None
    status: str | None = None
    transfer_state: str | None = None
    transaction_id: str | None = None
    provider: str | None = None
    channel: str | None = None
    sold_at: str | None = None


class SalePage(Result):
    sales: list[Sale]
    next_cursor: str | None = None
    has_more: bool = False
