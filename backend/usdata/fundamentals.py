"""估值、分析师一致预期、公司概况 —— Yahoo quoteSummary。

Yahoo 的数值字段是 {"raw": 32.15, "fmt": "32.15"} 这种包装结构，
且不同票返回的模块集合不一致（小盘股常缺 defaultKeyStatistics）。
_raw() 统一解包并容忍缺失，避免每处都写一遍 .get().get()。
"""

from __future__ import annotations

from .http import yahoo_get

_SUMMARY_URL = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/{symbol}"

_VALUATION_MODULES = ["summaryDetail", "defaultKeyStatistics", "financialData"]
_PROFILE_MODULES = ["assetProfile"]


def _raw(summary: dict, module: str, key: str):
    """取 summary[module][key]，自动解开 {"raw": ...} 包装。缺失返回 None。"""
    node = (summary or {}).get(module)
    if not isinstance(node, dict):
        return None
    v = node.get(key)
    if isinstance(v, dict):
        v = v.get("raw")
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float, str)) else None


def parse_valuation(summary: dict) -> dict:
    return {
        "pe_ttm": _raw(summary, "summaryDetail", "trailingPE"),
        "pe_forward": _raw(summary, "defaultKeyStatistics", "forwardPE"),
        "pb": _raw(summary, "defaultKeyStatistics", "priceToBook"),
        "ps": _raw(summary, "summaryDetail", "priceToSalesTrailing12Months"),
        "peg": _raw(summary, "defaultKeyStatistics", "pegRatio"),
        "ev_ebitda": _raw(summary, "defaultKeyStatistics", "enterpriseToEbitda"),
        "dividend_yield": _raw(summary, "summaryDetail", "dividendYield"),
        "market_cap": _raw(summary, "summaryDetail", "marketCap"),
    }


def parse_analyst(summary: dict) -> dict:
    return {
        "target_mean": _raw(summary, "financialData", "targetMeanPrice"),
        "target_high": _raw(summary, "financialData", "targetHighPrice"),
        "target_low": _raw(summary, "financialData", "targetLowPrice"),
        "recommendation": _raw(summary, "financialData", "recommendationKey"),
        "analyst_count": _raw(summary, "financialData", "numberOfAnalystOpinions"),
    }


def parse_profile(summary: dict) -> dict:
    return {
        "sector": _raw(summary, "assetProfile", "sector"),
        "industry": _raw(summary, "assetProfile", "industry"),
        "employees": _raw(summary, "assetProfile", "fullTimeEmployees"),
        "country": _raw(summary, "assetProfile", "country"),
        "website": _raw(summary, "assetProfile", "website"),
        "summary": _raw(summary, "assetProfile", "longBusinessSummary"),
    }


def _fetch_summary(symbol: str, modules: list[str]) -> dict:
    r = yahoo_get(_SUMMARY_URL.format(symbol=symbol.strip().upper()),
                  params={"modules": ",".join(modules)})
    r.raise_for_status()
    result = (((r.json() or {}).get("quoteSummary") or {}).get("result") or [])
    return result[0] if result else {}


def valuation(symbol: str) -> dict:
    return parse_valuation(_fetch_summary(symbol, _VALUATION_MODULES))


def analyst(symbol: str) -> dict:
    return parse_analyst(_fetch_summary(symbol, _VALUATION_MODULES))


def profile(symbol: str) -> dict:
    out = parse_profile(_fetch_summary(symbol, _PROFILE_MODULES))
    out["name"] = symbol.strip().upper()
    return out
