"""Domain lookups that do not touch the user's account."""

from __future__ import annotations

import json
from typing import Annotated, Literal

from mcp.server.apps import Apps, ResourceCsp
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from nameai_mcp import config, limits
from nameai_mcp.api import client, lookup as api, quota
from nameai_mcp.api.errors import NameAIAPIError
from nameai_mcp.schemas.inputs import Domain, Tld
from nameai_mcp.schemas.outputs import DomainQuote, MarketListing, MarketResults, SearchResults, TldPrice, TldRequirements, Whois
from nameai_mcp.tools.annotations import READ
from nameai_mcp.views.market_app_html import MARKET_APP_HTML, MARKET_APP_URI
from nameai_mcp.views.search_app_html import SEARCH_APP_HTML, SEARCH_APP_URI

_MARKET_MAX = 25


async def search_domain(domain: Domain, include_alternates: bool = True) -> SearchResults:
    """Check whether a domain is available and, for the same label, whether its
    common alternate TLDs are too (e.g. querying "acme.com" also returns
    "acme.ai", "acme.io", ...).

    Args:
        domain: A domain name to check, e.g. "example.ai".
        include_alternates: When true (default), also return sibling TLDs for
            the same label. When false, only the exact domain is returned.
    """
    await quota.charge("search_domain")
    rows = await api.search(domain)
    if not include_alternates and rows:
        rows = [r for r in rows if r.get("domain") == rows[0].get("domain")]
    return SearchResults(query=domain, results=rows)


def _listing_row(item: dict) -> MarketListing:
    domain = str(item.get("domain") or "")
    price = (item.get("price") or {}).get("bin")
    return MarketListing(
        # Seller's casing ("QuietHarbor.ai") for display; the URL uses the lowercase name.
        domain=item.get("display_name") or domain,
        price_usd=price if isinstance(price, (int, float)) else None,
        url=f"{config.API_BASE_URL}/{domain}?utm_source=mcp&utm_medium=connector",
    )


async def search_premium_domains(
    keyword: str = "",
    tld: str = "ai",
    min_price: int | None = None,
    max_price: int | None = None,
    sort: Literal["newest", "price_asc", "price_desc"] = "newest",
    limit: int = 10,
) -> MarketResults:
    """Search premium domain names for sale on name.ai (domain marketplace):
    find a domain to buy for a startup, product or brand, with buy-now prices
    (USD) and a link to each listing, where the purchase happens.

    Use when the user wants a name for a startup, product or brand, or wants
    to browse domains to buy, optionally within a budget.

    `keyword` matches text inside the domain name, so pass ONE short word
    ("legal", "pay", "health"), not a sentence. For a business idea, call
    this several times with different related words, or leave keyword empty
    to browse the newest premium names. To check whether one specific domain
    is free to register, use search_domain instead. Nothing is bought.

    Args:
        keyword: One short word the domain name should contain. Empty = browse.
        tld: TLD without the dot, e.g. "ai" (default) or "com". Empty = any.
        min_price: Lowest buy-now price in USD.
        max_price: Highest buy-now price in USD.
        sort: "newest" (default), "price_asc" or "price_desc".
        limit: Number of results, 1 to 25 (default 10).
    """
    params: dict[str, str | int] = {"limit": max(1, min(_MARKET_MAX, limit))}
    if keyword.strip():
        params["q"] = keyword.strip().lower()
    if tld.strip().lstrip("."):
        params["tld"] = tld.strip().lstrip(".").lower()
    if min_price is not None:
        params["min"] = max(0, min_price)
    if max_price is not None:
        params["max"] = max(0, max_price)
    if sort != "newest":
        params["sort"] = sort

    cache_key = json.dumps(params, sort_keys=True)
    data = limits.cache_get(cache_key)
    if data is None:
        if not limits.allow(client.user_id()):
            raise ToolError("Too many marketplace searches right now. Try again in a minute.")
        data = await api.market_listings(params)
        if data.get("items"):  # name.ai also answers an empty list when its search is down
            limits.cache_put(cache_key, data)
    page = data.get("page") or {}
    return MarketResults(
        query={k: v for k, v in params.items() if k != "limit"},
        results=[_listing_row(i) for i in data.get("items") or [] if i and i.get("domain")],
        total=page.get("total"),
        has_more=bool(page.get("has_more")),
        browse_url=f"{config.API_BASE_URL}/market",
    )


async def whois_lookup(domain: Domain) -> Whois:
    """Look up WHOIS/RDAP registration details for a domain: registrar,
    registrant, creation/expiration dates, nameservers.

    Each user has a small daily or monthly allowance, so look up only what is needed.

    Args:
        domain: A domain name to look up, e.g. "example.com".
    """
    await quota.charge("whois_lookup")
    found = (await api.whois(domain)).get("lookup") or {}
    return Whois(domain=found.get("domain") or domain, whois=found.get("result"))


async def tld_registration_price(
    tld: Tld,
    operation: Literal["register", "transfer", "renew", "restore"] = "register",
) -> TldPrice:
    """Get the current USD price for a domain-lifecycle operation on a TLD
    (new registration, transfer-in, renewal, or restore from redemption).

    This is name.ai's own registration price, not a marketplace price.

    Args:
        tld: The TLD, e.g. "ai" or "com".
        operation: One of "register", "transfer", "renew", "restore".
    """
    await quota.charge("tld_registration_price")
    tld = tld.lstrip(".").lower()
    data = await api.tld_price(tld, operation)
    cents = data.get("priceCents")
    return TldPrice(
        tld=data.get("tld") or tld,
        operation=data.get("op") or operation,
        price_usd=cents / 100 if isinstance(cents, (int, float)) else None,
    )


def _usd(minor: object) -> float | None:
    return minor / 100 if isinstance(minor, (int, float)) else None


async def domain_quote(
    domain: Domain,
    years: Annotated[int, Field(ge=1, le=10, description="Years to register for.")] = 1,
) -> DomainQuote:
    """Get the price of registering one specific domain: the total for the term and the yearly renewal, in USD.

    Pass the name itself without "www" or another subdomain.
    This does NOT check availability: use search_domain first. Prices are before tax; customers billed in India
    pay in INR plus GST. Some extensions have a longer minimum term, so read `years` in the answer. With no
    `total_usd`, read `reason`: do not guess a price. price_not_confirmed means the registrar did not
    confirm it: check that the name is available, then try once more. premium_price_temporarily_unavailable means
    try again shortly, even though `contact_us` is true. `premium` names cost more than the usual price;
    null means it could not be checked. `renewal_estimated` true means the renewal price is an estimate. Otherwise, with
    `contact_us` true the name is not sold online; `reason` not_available means the name cannot be
    registered because it is taken or reserved; otherwise `sellable` false means name.ai does not sell the extension.
    Nothing is reserved or bought, and the price is confirmed again at checkout.
    """
    await quota.charge("domain_quote")
    data = await api.domain_quote(domain, years)
    premium = bool(data.get("premium"))
    sellable = bool(data.get("sellable"))
    contact_us = bool(data.get("contactUs"))
    unconfirmed = bool(data.get("unconfirmed"))  # the registrar check failed or was skipped: it may be premium
    total = data.get("totalMinor") if premium else data.get("standardTotalMinor")
    renewal = data.get("renewMinor") if premium else data.get("standardRenewPerYearMinor")
    reason = data.get("reason")
    if data.get("termNotSold"):
        reason = "term_not_sold"
    elif unconfirmed:
        reason = "premium_price_temporarily_unavailable" if premium else "price_not_confirmed"
    elif sellable and not contact_us and total is None:
        reason = "price_unavailable"
    priced = sellable and not contact_us and not unconfirmed and not data.get("termNotSold")
    return DomainQuote(
        domain=data.get("domain") or domain,
        years=data.get("years") or years,
        sellable=sellable,
        premium=None if reason == "not_available" or (unconfirmed and not premium) else premium,
        contact_us=contact_us,
        total_usd=_usd(total) if priced else None,
        renewal_per_year_usd=_usd(renewal) if priced else None,
        renewal_estimated=priced and bool(data.get("renewalEstimated")),
        reason=reason,
        allowed_countries=data.get("allowedCountries"),
        allowed_years=data.get("allowedYears"),
    )


async def tld_requirements(tld: Tld) -> TldRequirements:
    """Get registration requirements for a TLD: allowed registration period
    range, whether an organization is required, allowed registrant
    countries, nameserver rules, and similar registry policy.

    Args:
        tld: The TLD, e.g. "ai" or "io".
    """
    await quota.charge("tld_requirements")
    tld = tld.lstrip(".").lower()
    try:
        data = await api.tld_metadata(tld)
    except NameAIAPIError as err:
        if err.status_code == 404:
            return TldRequirements(tld=tld, found=False, message=str(err))
        raise
    return TldRequirements.model_validate({"tld": tld, **data})


def build_apps() -> Apps:
    """The two searches also have an HTML view (MCP Apps) for hosts that can show one.

    MCPServer takes extensions only when it is constructed, so these tools go through Apps, not register().
    """
    apps = Apps()
    apps.add_html_resource(
        SEARCH_APP_URI,
        SEARCH_APP_HTML,
        name="search-results",
        title="Domain availability results",
        description="Renders search_domain results as availability cards with pricing.",
        # Same as the Content-Security-Policy inside the view.
        csp=ResourceCsp(
            connect_domains=[config.PUBLIC_URL, "https://name.ai"],
            resource_domains=["https://name.ai"],
            frame_domains=[],
        ),
        prefers_border=True,
    )
    apps.add_html_resource(
        MARKET_APP_URI,
        MARKET_APP_HTML,
        name="market-results",
        title="Premium domains for sale",
        description="Renders search_premium_domains results as a price list linking to name.ai listings.",
        # The view makes no network calls; links open through the host.
        csp=ResourceCsp(connect_domains=[], resource_domains=["https://name.ai"], frame_domains=[]),
        prefers_border=True,
    )
    apps.tool(resource_uri=SEARCH_APP_URI, title="Check domain availability", annotations=READ)(search_domain)
    apps.tool(resource_uri=MARKET_APP_URI, title="Search premium domains for sale", annotations=READ)(search_premium_domains)
    return apps


def register(mcp: MCPServer) -> None:
    mcp.tool(title="WHOIS lookup", annotations=READ)(whois_lookup)
    mcp.tool(title="TLD registration price", annotations=READ)(tld_registration_price)
    mcp.tool(title="TLD registration requirements", annotations=READ)(tld_requirements)
    mcp.tool(title="Domain price quote", annotations=READ)(domain_quote)
