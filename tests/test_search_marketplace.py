"""search_premium_domains: params sent to name.ai, result mapping, cache and limits."""

import pytest

from nameai_mcp import limits

PATH = "/api/market/listings"
ITEMS = {
    "items": [
        {"id": "1", "domain": "quietharbor.ai", "display_name": "QuietHarbor.ai", "price": {"bin": 550000, "floor": None}},
        {"id": "2", "domain": "greco.ai", "display_name": None, "price": {"bin": None, "floor": None}},
        {"id": "3", "domain": "", "price": {"bin": 1}},
    ],
    "page": {"total": 42, "has_more": True},
}


@pytest.fixture(autouse=True)
def listings(nameai):
    nameai.on("GET", PATH, ITEMS)


def test_maps_rows_and_page(call):
    _, result = call("search_premium_domains", keyword="Harbor")
    assert result["total"] == 42 and result["has_more"] is True
    first, second = result["results"]  # row without a domain dropped
    assert first["domain"] == "QuietHarbor.ai" and first["price_usd"] == 550000
    assert first["url"].startswith("https://name.ai/quietharbor.ai?")
    assert second["price_usd"] is None


def test_sends_filters_and_caps_limit(call, nameai):
    call("search_premium_domains", keyword=" Legal ", tld=".AI", min_price=1000, max_price=50000, sort="price_asc", limit=99)
    assert dict(nameai.calls("GET", PATH)[0].url.params) == {
        "limit": "25", "q": "legal", "tld": "ai", "min": "1000", "max": "50000", "sort": "price_asc",
    }  # fmt: skip


def test_has_a_card_view(rpc):
    tools = {t["name"]: t for t in rpc("tools/list").json()["result"]["tools"]}
    assert tools["search_premium_domains"]["_meta"]["ui"]["resourceUri"] == "ui://nameai/market-results.html"
    assert "ui" in tools["search_domain"]["_meta"]


def test_same_query_is_served_from_cache(call, nameai):
    call("search_premium_domains", keyword="pay")
    call("search_premium_domains", keyword="pay")
    assert len(nameai.calls("GET", PATH)) == 1


def test_an_empty_answer_is_not_kept(call, nameai):
    nameai.on("GET", PATH, {"items": [], "page": {}}, ITEMS)
    call("search_premium_domains", keyword="pay")
    assert call("search_premium_domains", keyword="pay")[1]["total"] == 42


def test_one_user_cannot_use_up_the_shared_limit(call, nameai):
    for i in range(limits.PER_USER_PER_MIN):
        assert limits.allow("user-1")
    is_error, text = call("search_premium_domains", keyword="one-more")
    assert is_error and "Too many" in text
    assert nameai.calls("GET", PATH) == []


def test_global_cap_and_new_minute(nameai):
    for i in range(limits.GLOBAL_PER_MIN):
        assert limits.allow(f"u{i}", now=60.0)
    assert not limits.allow("other", now=60.0)
    assert limits.allow("other", now=120.0)


def test_cache_expires(nameai):
    limits.cache_put("k", 1, now=0.0)
    assert limits.cache_get("k", now=10.0) == 1
    assert limits.cache_get("k", now=limits.CACHE_TTL_SEC + 1.0) is None
