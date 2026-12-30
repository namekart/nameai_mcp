"""Every tool, called over HTTP: what name.ai receives and what the model gets back."""

import json

import httpx
import pytest

KEY = "3d0b6a52-9f21-4b0c-8e2c-0f77b1c0a911"
V1 = "/api/v1"
AM = f"{V1}/aftermarket"
OFFER = {"offer_id": "o1", "domain": "quietharbor.com", "price_cents": 2900, "currency": "USD", "age_years": 14}
ORDER = {"order_id": "d1", "order_number": 100042, "status": "delivered", "charged_cents": 2900, "items": [{"domain": "quietharbor.com"}]}
LISTING = {"domain": "example.ai", "status": "live", "bin_price": "2500.00", "visible": True}
BACKORDER = {"id": "b1", "domain": "quietharbor.com", "status": "pending", "max_budget_cents": 50000}
CASE = {"id": "c1", "domain": "brightlane.com", "status": "pending_payment", "pay_url": "https://name.ai/cart"}
PAGE = {"page": 1, "total": 1, "has_more": False}

# tool, arguments, method, path, query or JSON body sent, answer, one field of the result
CASES = [
    ("get_account", {}, "GET", f"{V1}/me", {}, {"user": {"id": "u1", "email": "a@b.co"}, "token": {"effective_scopes": ["cart:read"]}}, ("permissions", ["cart:read"])),
    ("search_catalogue", {"tlds": [".COM", "net"], "min_age": 10, "has_traffic": True, "sort": "price-asc", "limit": 5}, "GET", f"{AM}/offers", [("tld", "com"), ("tld", "net"), ("min_age", "10"), ("has_traffic", "true"), ("sort", "price-asc"), ("limit", "5")], {"offers": [OFFER], "next_cursor": "n", "has_more": True}, ("next_cursor", "n")),
    ("get_catalogue_domain", {"domain": "quietharbor.com", "live": True}, "GET", f"{AM}/offers/quietharbor.com", {"live": "true"}, {"offer": OFFER, "live": {"available": True}}, ("live", {"available": True})),
    ("get_cart", {}, "GET", f"{AM}/cart", {}, {"items": [], "total_cents": 0}, ("total_cents", 0)),
    ("add_to_cart", {"domain": "quietharbor.com", "expected_price_cents": 2900}, "POST", f"{AM}/cart/items", {"domain": "quietharbor.com", "expected_price_cents": 2900}, (201, {"item": {"cart_item_id": "i1"}}), ("item", {"cart_item_id": "i1"})),
    ("remove_from_cart", {"cart_item_id": "i1"}, "DELETE", f"{AM}/cart/items/i1", {}, {"removed": True, "cart_item_id": "i1"}, ("removed", True)),
    ("buy_domain", {"domain": "quietharbor.com", "expected_price_cents": 2900, "idempotency_key": KEY}, "POST", f"{AM}/orders", {"domain": "quietharbor.com", "expected_price_cents": 2900}, (201, ORDER), ("status", "delivered")),
    ("buy_cart", {"cart_item_ids": ["i1"], "idempotency_key": KEY}, "POST", f"{AM}/orders", {"cart": True, "cart_item_ids": ["i1"]}, (201, ORDER), ("charged_cents", 2900)),
    ("get_order", {"order_id": "d1"}, "GET", f"{AM}/orders/d1", {}, ORDER, ("order_number", 100042)),
    ("list_backorders", {"status": "pending"}, "GET", f"{V1}/backorders", {"status": "pending", "page": "1"}, {"data": [BACKORDER], **PAGE}, ("total", 1)),
    ("create_backorder", {"domain": "quietharbor.com", "max_budget_cents": 50000}, "POST", f"{V1}/backorders", {"domain": "quietharbor.com", "max_budget_cents": 50000}, (201, {"backorder": BACKORDER}), None),
    ("cancel_backorder", {"backorder_id": "b1"}, "POST", f"{V1}/backorders/b1/cancel", {}, {"backorder": BACKORDER}, None),
    ("list_brokerage_requests", {}, "GET", f"{V1}/brokerage", {"page": "1"}, {"data": [CASE], **PAGE}, ("total", 1)),
    ("get_brokerage_request", {"request_id": "c1"}, "GET", f"{V1}/brokerage/c1", {}, {"request": CASE}, None),
    ("create_brokerage_request", {"domain": "brightlane.com", "offer_price_cents": 500000}, "POST", f"{V1}/brokerage", {"domain": "brightlane.com", "offer_price_cents": 500000}, (201, {"request": CASE, "reused": False}), ("reused", False)),
    ("list_my_listings", {"status": "live"}, "GET", f"{V1}/seller/listings", {"status": "live", "limit": "50"}, {"data": [LISTING], "next_cursor": None, "has_more": False}, ("has_more", False)),
    ("get_my_listing", {"domain": "example.ai"}, "GET", f"{V1}/seller/listings/example.ai", {}, {"listing": LISTING}, None),
    ("update_my_listing", {"domain": "example.ai", "bin_price": 2500, "visible": False}, "PATCH", f"{V1}/seller/listings/example.ai", {"bin_price": 2500, "visible": False}, {"outcome": "updated", "changed": ["bin_price"], "listing": LISTING}, ("outcome", "updated")),
    ("delist_my_listing", {"domain": "example.ai"}, "POST", f"{V1}/seller/listings/example.ai/delist", {}, {"outcome": "updated", "listing": LISTING}, ("outcome", "updated")),
    ("relist_my_listing", {"domain": "example.ai"}, "POST", f"{V1}/seller/listings/example.ai/relist", {"offers_enabled": True}, {"outcome": "updated", "listing": LISTING}, ("outcome", "updated")),
    ("list_my_sales", {"since": "2026-12-01T00:00:00Z"}, "GET", f"{V1}/seller/sales", {"since": "2026-12-01T00:00:00+00:00", "limit": "50"}, {"data": [{"id": "s1", "type": "sale", "price": "2500.00"}], "has_more": False}, ("has_more", False)),
    ("whois_lookup", {"domain": "example.com"}, "POST", "/api/tools/whois", {"domain": "example.com"}, {"lookup": {"domain": "example.com", "result": {"registrar": "R"}}}, ("whois", {"registrar": "R"})),
    ("tld_registration_price", {"tld": ".AI"}, "GET", "/api/pricing/tld", {"tld": "ai", "op": "register"}, {"tld": "ai", "op": "register", "priceCents": 8999}, ("price_usd", 89.99)),
    ("tld_requirements", {"tld": "ai"}, "GET", "/api/tlds/ai/metadata", {}, {"tld": "ai", "minYears": 2}, ("minYears", 2)),
    ("search_domain", {"domain": "acme.ai", "include_alternates": False}, "POST", "/api/domain/search", {"q": "acme.ai"}, httpx.Response(200, text='{"kind":"row","domain":"acme.ai"}\n{"kind":"row","domain":"acme.io"}\n{"kind":"done"}\n'), ("results", [{"domain": "acme.ai"}])),
    ("search_premium_domains", {"keyword": "pay"}, "GET", "/api/market/listings", {"limit": "10", "q": "pay", "tld": "ai"}, {"items": [], "page": {"total": 0}}, ("total", 0)),
    ("domain_quote", {"domain": "quietharbor.com", "years": 2}, "GET", "/api/domain/register/quote", {"domain": "quietharbor.com", "years": "2"}, {"domain": "quietharbor.com", "years": 2, "sellable": True, "premium": False, "standardTotalMinor": 2598, "standardRenewPerYearMinor": 1499}, ("total_usd", 25.98)),
    ("dns_records", {"domain": "example.ai"}, "GET", f"{V1}/dns/example.ai", {}, {"domain": "example.ai", "managed": True, "records": [{"type": "A"}]}, ("records", [{"type": "A"}])),
]  # fmt: skip


@pytest.mark.parametrize("tool,args,method,path,sent,answer,expected", CASES, ids=[c[0] for c in CASES])
def test_tool(call, nameai, tool, args, method, path, sent, answer, expected):
    nameai.on(method, path, answer)
    is_error, result = call(tool, **args)
    assert not is_error, result
    (request,) = nameai.calls(method, path)
    assert request.headers["authorization"] == "Bearer user-token"
    assert request.headers["x-nameai-mcp-key"] == "test-server-key"
    if isinstance(sent, list):
        assert request.url.params.multi_items() == sent
    elif method == "GET":
        assert dict(request.url.params) == sent
    else:
        assert (json.loads(request.content) if request.content else {}) == sent
    if expected:
        assert result[expected[0]] == expected[1]


def test_every_tool_has_a_case_and_complete_metadata(rpc):
    tools = rpc("tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == {c[0] for c in CASES}
    for t in tools:
        assert t["title"] and t["description"], t["name"]
        assert t["inputSchema"]["type"] == t["outputSchema"]["type"] == "object", t["name"]
        assert "readOnlyHint" in t["annotations"] and "destructiveHint" in t["annotations"], t["name"]
    by_name = {t["name"]: t for t in tools}
    for name in ("buy_domain", "buy_cart"):
        assert by_name[name]["annotations"]["destructiveHint"] is True
        assert "idempotency_key" in by_name[name]["inputSchema"]["required"]
        assert "REAL MONEY" in by_name[name]["description"]


# Money
def test_buying_sends_the_idempotency_key(call, nameai):
    nameai.on("POST", f"{AM}/orders", (201, ORDER))
    call("buy_domain", domain="quietharbor.com", expected_price_cents=2900, idempotency_key=KEY)
    assert nameai.calls("POST", f"{AM}/orders")[0].headers["idempotency-key"] == KEY


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("slow"),
        httpx.Response(504, text="<html>gateway</html>"),
        (500, {"error": "No further charge was made.", "code": "internal_error"}),
        (503, {"error": "Buying is paused.", "code": "unavailable"}),
    ],
)
def test_a_purchase_is_never_repeated_by_the_server(call, nameai, failure):
    nameai.on("POST", f"{AM}/orders", failure)
    is_error, text = call("buy_domain", domain="quietharbor.com", expected_price_cents=2900, idempotency_key=KEY)
    assert is_error
    assert len(nameai.calls("POST", f"{AM}/orders")) == 1
    if not (isinstance(failure, tuple) and failure[0] == 503):
        assert KEY in text and "may have gone through" in text
    else:
        assert "Buying is paused." in text


def test_short_wallet_gives_the_add_funds_link(call, nameai):
    nameai.on("POST", f"{AM}/orders", (402, {"error": "Not enough funds.", "code": "insufficient_funds", "add_funds_url": "https://name.ai/buyer/wallet/topup", "shortfall_cents": 900}))
    is_error, text = call("buy_domain", domain="quietharbor.com", expected_price_cents=2900, idempotency_key=KEY)
    assert is_error
    for part in ("Not enough funds.", "insufficient_funds", "https://name.ai/buyer/wallet/topup", "900"):
        assert part in text


def test_refunded_order_keeps_its_message(call, nameai):
    nameai.on("POST", f"{AM}/orders", (409, {"order_id": "d1", "status": "refunded", "message": "Someone else got it first."}))
    is_error, text = call("buy_domain", domain="quietharbor.com", expected_price_cents=2900, idempotency_key=KEY)
    assert is_error and "Someone else got it first." in text and "refunded" in text


def test_an_odd_order_answer_is_still_a_result(call, nameai):
    nameai.on("POST", f"{AM}/orders", (201, {"order_id": "d1", "status": "new_status", "surprise": 1}))
    is_error, result = call("buy_cart", cart_item_ids=["i1"], idempotency_key=KEY)
    assert not is_error and result["surprise"] == 1


# Errors
def test_missing_permission_says_what_to_change(call, nameai):
    nameai.on("GET", f"{AM}/cart", (403, {"error": {"code": "insufficient_scope", "message": "No.", "required_scope": "cart:read"}}))
    is_error, text = call("get_cart")
    assert is_error and "Read access to Cart" in text


def test_a_disconnected_app_is_told_to_reconnect(call, nameai):
    nameai.on("POST", "/api/internal/mcp-usage/consume", (403, {"error": {"code": "unauthenticated", "message": "No."}}))
    is_error, text = call("whois_lookup", domain="example.com")
    assert is_error and "reconnect name.ai" in text
    assert nameai.calls("POST", "/api/tools/whois") == []


def test_identity_check_says_where_to_do_it(call, nameai):
    nameai.on("POST", f"{V1}/backorders", (403, {"error": {"code": "kyc_required", "message": "Verify your identity once to place backorders."}}))
    is_error, text = call("create_backorder", domain="example.com")
    assert is_error and "on the name.ai website" in text


def test_rate_limit_says_when_to_retry(call, nameai):
    nameai.on("GET", f"{V1}/me", (429, {"error": {"code": "rate_limited", "message": "Slow down."}}, {"retry-after": "12"}))
    is_error, text = call("get_account")
    assert is_error and "Slow down." in text and "12 seconds" in text


def test_a_read_is_retried_once(call, nameai):
    nameai.on("GET", f"{AM}/cart", (502, {}), {"items": []})
    assert call("get_cart")[0] is False
    nameai.on("GET", f"{AM}/cart", httpx.ConnectError("down"))
    nameai.requests.clear()
    is_error, text = call("get_cart")
    assert is_error and "did not answer" in text
    assert len(nameai.calls("GET", f"{AM}/cart")) == 2


def test_other_writes_are_not_repeated(call, nameai):
    nameai.on("POST", f"{V1}/backorders", httpx.ReadTimeout("slow"))
    is_error, text = call("create_backorder", domain="quietharbor.com")
    assert is_error and "not known whether" in text
    assert len(nameai.calls("POST", f"{V1}/backorders")) == 1


def test_html_error_page_does_not_leak(call, nameai):
    nameai.on("GET", f"{V1}/me", httpx.Response(500, text="<html>stack trace</html>"))
    is_error, text = call("get_account")
    assert is_error and "stack trace" not in text and "500" in text


# Input
@pytest.mark.parametrize(
    "tool,args",
    [
        ("get_catalogue_domain", {"domain": "../me"}),
        ("get_catalogue_domain", {"domain": ".."}),
        ("delist_my_listing", {"domain": "a.com/../b.com"}),
        ("get_order", {"order_id": "../cart"}),
        ("tld_requirements", {"tld": ".."}),
        ("buy_domain", {"domain": "a.com", "expected_price_cents": 0, "idempotency_key": KEY}),
        ("buy_domain", {"domain": "a.com", "expected_price_cents": 100}),
        ("buy_cart", {"cart_item_ids": [], "idempotency_key": KEY}),
        ("update_my_listing", {"domain": "a.com"}),
        ("no_such_tool", {}),
        ("dns_records", {"domain": "../me"}),
        ("domain_quote", {"domain": "a.com", "years": 11}),
    ],
)
def test_bad_input_never_reaches_name_ai(rpc, nameai, tool, args):
    payload = rpc("tools/call", {"name": tool, "arguments": args}).json()
    assert "error" in payload or payload["result"]["isError"]
    assert [r.url.path for r in nameai.requests] == ["/api/oauth/introspect"]


# Quotes and DNS
@pytest.mark.parametrize(
    "answer,total,renewal",
    [
        ({"sellable": True, "premium": True, "totalMinor": 500000, "renewMinor": 90000}, 5000.0, 900.0),
        ({"sellable": True, "premium": True, "contactUs": True, "totalMinor": 500000}, None, None),
        ({"sellable": False, "premium": False}, None, None),
        ({"sellable": True, "premium": False, "unconfirmed": True, "standardTotalMinor": 1299}, None, None),
        ({"sellable": True, "premium": False, "termNotSold": True, "allowedYears": [1]}, None, None),
        ({"sellable": True, "premium": False, "standardTotalMinor": None}, None, None),
    ],
    ids=["premium", "contact-us", "not-sold", "unconfirmed", "term-not-sold", "no-price"],
)
def test_quote_prices_only_what_can_be_bought_online(call, nameai, answer, total, renewal):
    nameai.on("GET", "/api/domain/register/quote", {"domain": "a.com", "years": 1, **answer})
    is_error, result = call("domain_quote", domain="a.com")
    assert not is_error, result
    assert (result["total_usd"], result["renewal_per_year_usd"]) == (total, renewal)


@pytest.mark.parametrize(
    "answer,premium,contact_us,reason",
    [
        ({"premium": False}, None, False, "price_not_confirmed"),
        ({"premium": True, "contactUs": True, "reason": "premium_unpriceable"}, True, True, "premium_price_temporarily_unavailable"),
    ],
    ids=["may-be-premium", "known-premium"],
)
def test_a_failed_registrar_check_is_not_shown_as_a_standard_name(call, nameai, answer, premium, contact_us, reason):
    nameai.on("GET", "/api/domain/register/quote", {"domain": "a.com", "years": 1, "sellable": True, "unconfirmed": True, **answer})
    is_error, result = call("domain_quote", domain="a.com")
    assert not is_error, result
    assert (result["premium"], result["contact_us"], result["reason"], result["total_usd"]) == (premium, contact_us, reason, None)


def test_a_slow_quote_is_not_sent_twice(call, nameai):
    nameai.on("GET", "/api/domain/register/quote", httpx.ReadTimeout("slow"))
    is_error, text = call("domain_quote", domain="a.com")
    assert is_error and "did not answer" in text
    assert len(nameai.calls("GET", "/api/domain/register/quote")) == 1


def test_a_taken_name_has_no_price_and_says_so(call, nameai):
    nameai.on("GET", "/api/domain/register/quote", {"domain": "a.com", "years": 1, "sellable": False, "premium": False, "reason": "not_available", "unconfirmed": False})
    is_error, result = call("domain_quote", domain="a.com")
    assert not is_error, result
    assert (result["sellable"], result["premium"], result["reason"], result["total_usd"]) == (False, None, "not_available", None)


def test_unreadable_nameservers_are_not_reported_as_hosted_elsewhere(call, nameai):
    nameai.on("GET", f"{V1}/dns/a.com", {"domain": "a.com", "managed": None, "nameservers": [], "records": []})
    is_error, result = call("dns_records", domain="a.com")
    assert not is_error, result
    assert result["managed"] is None


def test_an_estimated_renewal_price_is_marked(call, nameai):
    nameai.on("GET", "/api/domain/register/quote", {"domain": "a.com", "years": 1, "sellable": True, "premium": True, "totalMinor": 500000, "renewMinor": 500000, "renewalEstimated": True})
    is_error, result = call("domain_quote", domain="a.com")
    assert not is_error and result["renewal_estimated"] is True


def test_no_quote_without_allowance(call, nameai):
    nameai.on("POST", "/api/internal/mcp-usage/consume", {"allowed": False, "message": "4 searches a day used."})
    is_error, text = call("domain_quote", domain="a.com")
    assert is_error and "4 searches" in text
    assert nameai.calls("GET", "/api/domain/register/quote") == []


def test_dns_without_permission_says_what_to_change(call, nameai):
    nameai.on("GET", f"{V1}/dns/a.com", (403, {"error": {"code": "insufficient_scope", "message": "No.", "required_scope": "dns:read"}}))
    is_error, text = call("dns_records", domain="a.com")
    assert is_error and "Read access to DNS records" in text


# Lookup allowance
@pytest.mark.parametrize(
    "answer,message", [({"allowed": False, "message": "3 lookups a day used."}, "3 lookups"), ((500, {}), "unavailable")]
)
def test_no_lookup_without_allowance(call, nameai, answer, message):
    nameai.on("POST", "/api/internal/mcp-usage/consume", answer)
    is_error, text = call("whois_lookup", domain="example.com")
    assert is_error and message in text
    assert nameai.calls("POST", "/api/tools/whois") == []


def test_unknown_tld_is_an_answer_not_an_error(call):
    is_error, result = call("tld_requirements", tld="nope")
    assert not is_error and result["found"] is False
