"""个股新闻 —— Yahoo finance search 的 news 数组。

Yahoo 没有独立的新闻端点，新闻挂在 search 结果里（同一响应还带 quotes 匹配项）。
时间戳是 Unix 秒，按 UTC 转串，与数据层其余部分口径一致。
"""

from __future__ import annotations

from datetime import datetime, timezone

from .http import yahoo_get

_SEARCH_URL = "https://query2.finance.yahoo.com/v1/finance/search"


def _ts(v) -> str | None:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    return datetime.fromtimestamp(v, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def parse_search_news(raw: dict, limit: int) -> list[dict]:
    """search 响应 → 新闻列表。无标题的条目丢弃（偶有空壳广告位）。"""
    items = (raw or {}).get("news") or []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        title = it.get("title")
        if not title:
            continue
        out.append({
            "title": title,
            "publisher": it.get("publisher"),
            "time": _ts(it.get("providerPublishTime")),
            "link": it.get("link"),
        })
        if len(out) >= limit:
            break
    return out


def news(symbol: str, limit: int = 15) -> list[dict]:
    """个股近期新闻。查不到返回空列表。"""
    r = yahoo_get(_SEARCH_URL, params={
        "q": symbol.strip().upper(), "newsCount": max(1, min(limit, 30)),
        "quotesCount": 1,
    })
    r.raise_for_status()
    return parse_search_news(r.json(), limit)
