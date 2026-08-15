"""报价解析单测（离线）+ 联网冒烟（live）。"""
import pytest

from usdata import quote as q


def _raw(**over):
    base = {
        "symbol": "AAPL", "shortName": "Apple Inc.",
        "regularMarketPrice": 195.5, "regularMarketOpen": 193.0,
        "regularMarketDayHigh": 196.2, "regularMarketDayLow": 192.8,
        "regularMarketPreviousClose": 192.0,
        "regularMarketChangePercent": 1.8229,
        "regularMarketVolume": 51234567,
        "marketCap": 3020000000000, "currency": "USD",
    }
    base.update(over)
    return base


def test_parse_yahoo_quote_maps_fields():
    out = q.parse_yahoo_quote(_raw())
    assert out["code"] == "AAPL"
    assert out["name"] == "Apple Inc."
    assert out["price"] == pytest.approx(195.5)
    assert out["prev_close"] == pytest.approx(192.0)
    assert out["change_pct"] == pytest.approx(1.82, abs=0.01)
    assert out["mcap"] == 3020000000000
    assert out["currency"] == "USD"


def test_parse_yahoo_quote_tolerates_missing_fields():
    """字段缺失必须返回 None 而不是 KeyError —— 盘前盘后有些字段确实不返回。"""
    out = q.parse_yahoo_quote({"symbol": "XYZ"})
    assert out["code"] == "XYZ"
    assert out["price"] is None
    assert out["change_pct"] is None
    assert out["mcap"] is None


def test_parse_yahoo_quote_rejects_non_numeric():
    out = q.parse_yahoo_quote(_raw(regularMarketPrice="N/A"))
    assert out["price"] is None


@pytest.mark.live
def test_quotes_live():
    out = q.quotes(["AAPL", "MSFT"])
    assert set(out) == {"AAPL", "MSFT"}
    assert out["AAPL"]["price"] > 0
    assert out["AAPL"]["currency"] == "USD"


@pytest.mark.live
def test_indices_live():
    out = q.indices()
    keys = {i["key"] for i in out}
    assert {"spx", "ndx", "dji"} <= keys
    assert all(i["price"] is not None for i in out)
