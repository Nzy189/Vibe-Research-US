"""K 线解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import kline as k


def _chart(**over):
    base = {
        "chart": {"result": [{
            "timestamp": [1704153600, 1704240000],   # 2024-01-02, 2024-01-03 UTC
            "indicators": {"quote": [{
                "open": [187.15, 184.22], "high": [188.44, 185.88],
                "low": [183.89, 183.43], "close": [185.64, 184.25],
                "volume": [82488700, 58414500],
            }]},
        }], "error": None}
    }
    base["chart"]["result"][0].update(over)
    return base


def test_parse_yahoo_chart_rows():
    rows = k.parse_yahoo_chart(_chart())
    assert len(rows) == 2
    assert rows[0]["date"] == "2024-01-02"
    assert rows[0]["close"] == pytest.approx(185.64)
    assert rows[1]["volume"] == 58414500


def test_parse_yahoo_chart_skips_null_bars():
    """Yahoo 在停牌/半日市会返回 null 收盘价，这种条目必须丢掉而不是变成 0。"""
    raw = _chart()
    raw["chart"]["result"][0]["indicators"]["quote"][0]["close"] = [185.64, None]
    rows = k.parse_yahoo_chart(raw)
    assert len(rows) == 1
    assert rows[0]["date"] == "2024-01-02"


def test_parse_yahoo_chart_empty_result():
    assert k.parse_yahoo_chart({"chart": {"result": [], "error": None}}) == []
    assert k.parse_yahoo_chart({}) == []


@pytest.mark.live
def test_kline_live():
    rows = k.kline("AAPL", "1d", "1mo")
    assert len(rows) > 10
    assert rows[0]["date"] < rows[-1]["date"]      # 升序
    assert all(r["close"] > 0 for r in rows)
