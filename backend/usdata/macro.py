"""宏观 —— 美债收益率曲线（Treasury）、COT 持仓（CFTC）、财报日历（Nasdaq）。

Treasury 与 CFTC 是 S 级源（政府数据，可商用可再分发）；Nasdaq 财报日历是 C 级，
仅供个人研究使用。
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from .http import plain_get

_TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all"
    "?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
)
_CFTC_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
_NASDAQ_EARNINGS_URL = "https://api.nasdaq.com/api/calendar/earnings"

# CSV 表头 → 我们的字段名。财政部表头带空格且大小写不稳，统一规范化后再查表。
_TENORS = {
    "1 mo": "1mo", "3 mo": "3mo", "6 mo": "6mo", "1 yr": "1y",
    "2 yr": "2y", "5 yr": "5y", "10 yr": "10y", "30 yr": "30y",
}


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_yield_curve(csv_text: str, limit: int = 30) -> list[dict]:
    """财政部 CSV → 按日期降序的收益率曲线。日期从 MM/DD/YYYY 转 YYYY-MM-DD。"""
    if not (csv_text or "").strip():
        return []
    rows = []
    for r in csv.DictReader(io.StringIO(csv_text)):
        raw_date = (r.get("Date") or "").strip()
        if not raw_date:
            continue
        try:
            d = datetime.strptime(raw_date, "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue
        row = {"date": d}
        for header, value in r.items():
            key = _TENORS.get((header or "").strip().lower())
            if key:
                row[key] = _f((value or "").strip())
        rows.append(row)
    rows.sort(key=lambda x: x["date"], reverse=True)
    return rows[:limit]


def yield_curve(year: int | None = None, limit: int = 30) -> list[dict]:
    """美债收益率曲线（1M~30Y，每日）。不传年份取当年。"""
    y = year or datetime.now(tz=timezone.utc).year
    r = plain_get(_TREASURY_URL.format(year=y))
    r.raise_for_status()
    return parse_yield_curve(r.text, limit)


def cot(limit: int = 20, market_contains: str | None = None) -> list[dict]:
    """CFTC 持仓报告（COT）。market_contains 按合约名模糊筛选。"""
    params = {"$limit": limit, "$order": "report_date_as_yyyy_mm_dd DESC"}
    if market_contains:
        params["$where"] = (
            f"upper(contract_market_name) like upper('%{market_contains}%')")
    r = plain_get(_CFTC_URL, params=params)
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else []


def earnings_calendar(date: str | None = None) -> list[dict]:
    """Nasdaq 财报日历。date 形如 YYYY-MM-DD，不传取今天（UTC）。"""
    d = date or datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
    r = plain_get(_NASDAQ_EARNINGS_URL, params={"date": d},
                  headers={"Accept": "application/json"})
    r.raise_for_status()
    rows = (((r.json() or {}).get("data") or {}).get("rows")) or []
    out = []
    for x in rows:
        if not isinstance(x, dict):
            continue
        out.append({
            "symbol": x.get("symbol"), "name": x.get("name"),
            "time": x.get("time"), "eps_forecast": x.get("epsForecast"),
        })
    return out
