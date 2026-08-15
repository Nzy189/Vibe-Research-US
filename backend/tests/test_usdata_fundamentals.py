"""基本面解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import fundamentals as f


def _summary():
    return {
        "summaryDetail": {
            "trailingPE": {"raw": 32.15}, "priceToSalesTrailing12Months": {"raw": 8.4},
            "dividendYield": {"raw": 0.0044}, "marketCap": {"raw": 3020000000000},
        },
        "defaultKeyStatistics": {
            "forwardPE": {"raw": 28.6}, "priceToBook": {"raw": 46.2},
            "pegRatio": {"raw": 2.9}, "enterpriseToEbitda": {"raw": 24.1},
        },
        "financialData": {
            "targetMeanPrice": {"raw": 215.0}, "targetHighPrice": {"raw": 250.0},
            "targetLowPrice": {"raw": 170.0},
            "recommendationKey": "buy", "numberOfAnalystOpinions": {"raw": 41},
        },
        "assetProfile": {
            "sector": "Technology", "industry": "Consumer Electronics",
            "fullTimeEmployees": 161000, "country": "United States",
            "website": "https://www.apple.com", "longBusinessSummary": "Apple Inc. designs...",
        },
    }


def test_parse_valuation_unwraps_raw():
    out = f.parse_valuation(_summary())
    assert out["pe_ttm"] == pytest.approx(32.15)
    assert out["pe_forward"] == pytest.approx(28.6)
    assert out["pb"] == pytest.approx(46.2)
    assert out["dividend_yield"] == pytest.approx(0.0044)
    assert out["market_cap"] == 3020000000000


def test_parse_valuation_missing_modules():
    """模块缺失（部分票没有 defaultKeyStatistics）必须给 None 而不是抛。"""
    out = f.parse_valuation({})
    assert out["pe_ttm"] is None
    assert out["peg"] is None


def test_parse_analyst():
    out = f.parse_analyst(_summary())
    assert out["target_mean"] == pytest.approx(215.0)
    assert out["recommendation"] == "buy"
    assert out["analyst_count"] == 41


def test_parse_analyst_no_coverage():
    out = f.parse_analyst({"financialData": {}})
    assert out["target_mean"] is None
    assert out["analyst_count"] is None


@pytest.mark.live
def test_valuation_live():
    out = f.valuation("AAPL")
    assert out["pe_ttm"] and out["pe_ttm"] > 0
    assert out["market_cap"] > 0


@pytest.mark.live
def test_profile_live():
    out = f.profile("AAPL")
    assert out["sector"] == "Technology"
    assert out["summary"]
