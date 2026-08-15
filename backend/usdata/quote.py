"""美股报价与指数 —— Yahoo quote 为主源。

解析与取数分离：parse_yahoo_quote 是纯函数，字段映射的正确性能离线测；
网络部分只负责把 raw 拿回来。上游项目把两者揉在一起，导致字段映射错了
（如 #28 的 turnover/changePct 键名根本不存在）只能靠联网测才发现。
"""

from __future__ import annotations

from .http import yahoo_get

_QUOTE_URL = "https://query2.finance.yahoo.com/v7/finance/quote"

# 美股核心指数。^GSPC/^IXIC/^DJI 是 Yahoo 的指数代码；VIX 用于看波动率环境。
_INDICES = (
    {"key": "spx", "name": "标普500", "symbol": "^GSPC"},
    {"key": "ndx", "name": "纳斯达克综合", "symbol": "^IXIC"},
    {"key": "dji", "name": "道琼斯", "symbol": "^DJI"},
    {"key": "rut", "name": "罗素2000", "symbol": "^RUT"},
    {"key": "vix", "name": "VIX 波动率", "symbol": "^VIX"},
)


def _num(v):
    """只接受真数字。Yahoo 偶尔回 'N/A' 或 None，直接转 float 会抛。"""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def parse_yahoo_quote(raw: dict) -> dict:
    """Yahoo quote 单条 → 统一结构。任何字段缺失都返回 None，不抛。"""
    pct = _num(raw.get("regularMarketChangePercent"))
    return {
        "code": raw.get("symbol"),
        "name": raw.get("shortName") or raw.get("longName") or raw.get("symbol"),
        "price": _num(raw.get("regularMarketPrice")),
        "open": _num(raw.get("regularMarketOpen")),
        "high": _num(raw.get("regularMarketDayHigh")),
        "low": _num(raw.get("regularMarketDayLow")),
        "prev_close": _num(raw.get("regularMarketPreviousClose")),
        "change_pct": round(pct, 2) if pct is not None else None,
        "volume": _num(raw.get("regularMarketVolume")),
        "mcap": _num(raw.get("marketCap")),
        "currency": raw.get("currency"),
    }


def quotes(symbols: list[str]) -> dict[str, dict]:
    """批量报价。ticker → 结构；查不到的 ticker 不出现在结果里。"""
    syms = [s.strip().upper() for s in symbols if s and s.strip()]
    if not syms:
        return {}
    r = yahoo_get(_QUOTE_URL, params={"symbols": ",".join(syms)})
    r.raise_for_status()
    rows = ((r.json() or {}).get("quoteResponse") or {}).get("result") or []
    out = {}
    for row in rows:
        if isinstance(row, dict) and row.get("symbol"):
            out[row["symbol"]] = parse_yahoo_quote(row)
    return out


def indices() -> list[dict]:
    """美股主要指数快照。取不到的档跳过，不让单个指数拖垮整块。"""
    got = quotes([i["symbol"] for i in _INDICES])
    out = []
    for idx in _INDICES:
        row = got.get(idx["symbol"])
        if not row:
            continue
        out.append({"key": idx["key"], "name": idx["name"],
                    "price": row["price"], "change_pct": row["change_pct"]})
    return out
