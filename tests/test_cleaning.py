from nameai_mcp.cleaning import clean_rows
from nameai_mcp.schemas.outputs import Backorder, Offer


def test_whole_cents_stay_whole_when_a_price_is_missing():
    rows = clean_rows([{"domain": "a.com", "price_cents": 2900}, {"domain": "b.com"}], Offer, key="domain")
    assert rows[0]["price_cents"] == 2900 and type(rows[0]["price_cents"]) is int
    assert rows[1]["price_cents"] is None


def test_drops_repeats_nameless_rows_and_unknown_fields():
    rows = clean_rows(
        [{"id": "1", "notes": "  ", "internal": 1}, {"id": "1"}, {"id": None}, "junk", {"id": "2", "notes": " x "}],
        Backorder,
        key="id",
    )
    assert [r["id"] for r in rows] == ["1", "2"]
    assert [r["notes"] for r in rows] == [None, "x"]
    assert "internal" not in rows[0]


def test_nothing_in_nothing_out():
    assert clean_rows(None, Offer, key="domain") == clean_rows([], Offer, key="domain") == []


def test_booleans_survive():
    from nameai_mcp.schemas.outputs import Listing

    rows = clean_rows([{"domain": "a.ai", "visible": False}, {"domain": "b.ai"}], Listing, key="domain")
    assert rows[0]["visible"] is False and rows[1]["visible"] is None
