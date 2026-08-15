"""历史 K 线 —— Yahoo chart（美股可回溯到 1984）。

时间戳一律按 UTC 转日期字符串。不做本地时区转换：本项目的数据层统一存 UTC，
时区是展示层的事，在这里转会导致同一根 K 线在不同机器上落到不同日期。
"""

from __future__ import annotations

from datetime import datetime, timezone

from .http import yahoo_get

_CHART_URL = "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}"

_PERIODS = ("1d", "1wk", "1mo")
_RANGES = ("1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max")


def parse_yahoo_chart(raw: dict) -> list[dict]:
    """Yahoo chart 响应 → 升序 K 线列表。收盘价为 null 的条目丢弃。"""
    result = ((raw or {}).get("chart") or {}).get("result") or []
    if not result:
        return []
    node = result[0] or {}
    stamps = node.get("timestamp") or []
    quotes = ((node.get("indicators") or {}).get("quote") or [{}])[0] or {}
    opens, highs = quotes.get("open") or [], quotes.get("high") or []
    lows, closes = quotes.get("low") or [], quotes.get("close") or []
    vols = quotes.get("volume") or []

    def at(seq, i):
        v = seq[i] if i < len(seq) else None
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    rows = []
    for i, ts in enumerate(stamps):
        close = at(closes, i)
        if close is None:          # 停牌/无成交，整根丢弃
            continue
        rows.append({
            "date": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
            "open": at(opens, i), "high": at(highs, i),
            "low": at(lows, i), "close": close, "volume": at(vols, i),
        })
    return rows


def kline(symbol: str, period: str = "1d", rng: str = "1y") -> list[dict]:
    """取历史 K 线。period/rng 非法值回落到默认，不抛。"""
    p = period if period in _PERIODS else "1d"
    r_ = rng if rng in _RANGES else "1y"
    resp = yahoo_get(_CHART_URL.format(symbol=symbol.strip().upper()),
                     params={"interval": p, "range": r_})
    resp.raise_for_status()
    return parse_yahoo_chart(resp.json())
