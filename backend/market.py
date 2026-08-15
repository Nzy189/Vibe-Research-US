"""美股市场总览数据层 —— 指数 + 板块 ETF + 市场宽度（大盘级公开数据，不涉个股推荐）。

省流量：全站共享一份缓存（TTL 默认 5 分钟），多个用户/多次打开只抓一次；
盘中 5 分钟刷新足够，非交易时段数据本就不变。数据源全免费、无 key。

板块用 SPDR 的 11 只 GICS 板块 ETF 代表，而不是自建成分股统计：ETF 报价一次请求
就能拿全，且是市场对该板块的实际定价，比自己按权重拼更准也更省。
"""

from __future__ import annotations

import time
from zoneinfo import ZoneInfo

from usdata import quote as qmod

# 美股交易时段判断用纽约时间；本项目使用者在迪拜（UTC+4），本地时间与盘中完全错位，
# 任何「今天/隔夜」的措辞都必须以纽约时间为准。
NEW_YORK = ZoneInfo("America/New_York")

_CACHE: dict = {}
_TTL = 300  # 5 分钟；全站共享，省数据源压力


def _cached(key: str, fn, valid=bool):
    """TTL 缓存。数据源故障的空结果不缓存（valid 判否），下次请求直接重试。"""
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < _TTL:
        return hit[1]
    val = fn()
    if valid(val):
        _CACHE[key] = (now, val)
    return val


# SPDR 板块 ETF —— GICS 11 大板块，一一对应。
_SECTOR_ETFS = (
    {"symbol": "XLK", "name": "信息技术", "name_en": "Information Technology"},
    {"symbol": "XLF", "name": "金融", "name_en": "Financials"},
    {"symbol": "XLV", "name": "医疗保健", "name_en": "Health Care"},
    {"symbol": "XLY", "name": "非必需消费", "name_en": "Consumer Discretionary"},
    {"symbol": "XLP", "name": "必需消费", "name_en": "Consumer Staples"},
    {"symbol": "XLE", "name": "能源", "name_en": "Energy"},
    {"symbol": "XLI", "name": "工业", "name_en": "Industrials"},
    {"symbol": "XLB", "name": "原材料", "name_en": "Materials"},
    {"symbol": "XLU", "name": "公用事业", "name_en": "Utilities"},
    {"symbol": "XLRE", "name": "房地产", "name_en": "Real Estate"},
    {"symbol": "XLC", "name": "通信服务", "name_en": "Communication Services"},
)


def _breadth_from(rows: list[dict]) -> dict:
    """按涨跌幅统计上涨/下跌/平盘家数。change_pct 缺失的不计入分母。"""
    up = down = flat = 0
    for r in rows or []:
        pct = r.get("change_pct")
        if not isinstance(pct, (int, float)) or isinstance(pct, bool):
            continue
        if pct > 0:
            up += 1
        elif pct < 0:
            down += 1
        else:
            flat += 1
    return {"up": up, "down": down, "flat": flat, "total": up + down + flat}


def get_indices() -> list[dict]:
    """美股主要指数快照（标普 / 纳指 / 道指 / 罗素 2000 / VIX）。"""
    return _cached("indices", qmod.indices)


def get_sector_etfs() -> list[dict]:
    """11 只 GICS 板块 ETF 的当日表现，按涨跌幅降序。"""
    def fetch():
        got = qmod.quotes([s["symbol"] for s in _SECTOR_ETFS])
        out = []
        for s in _SECTOR_ETFS:
            q = got.get(s["symbol"])
            if not q:
                continue
            out.append({
                "symbol": s["symbol"], "name": s["name"], "name_en": s["name_en"],
                "price": q["price"], "change_pct": q["change_pct"], "volume": q["volume"],
            })
        out.sort(key=lambda x: (x["change_pct"] is None, -(x["change_pct"] or 0)))
        return out

    return _cached("sector_etfs", fetch)


def market_session() -> str:
    """当前处于哪个时段：pre / open / after / closed。按纽约时间判断。

    只做粗判（不含节假日日历）：周末一律 closed；工作日按 9:30-16:00 为盘中，
    4:00-9:30 为盘前，16:00-20:00 为盘后。
    """
    from datetime import datetime

    now = datetime.now(tz=NEW_YORK)
    if now.weekday() >= 5:
        return "closed"
    minutes = now.hour * 60 + now.minute
    if 4 * 60 <= minutes < 9 * 60 + 30:
        return "pre"
    if 9 * 60 + 30 <= minutes < 16 * 60:
        return "open"
    if 16 * 60 <= minutes < 20 * 60:
        return "after"
    return "closed"


def get_overview() -> dict:
    """大盘总览：指数 + 板块 ETF + 由板块推出的宽度 + 当前时段。"""
    indices = get_indices()
    sectors = get_sector_etfs()
    return {
        "indices": indices,
        "sectors": sectors,
        "breadth": _breadth_from(sectors),
        "session": market_session(),
    }
