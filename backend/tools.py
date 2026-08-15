"""AI 工具层 —— 把后端已有的全部客观数据能力暴露成 function-calling 工具。

设计原则：
- **只给客观数据**：每个工具返回的都是公开可查的事实（行情/财报/申报/宏观），
  不含任何评分、排名倾向、买卖建议或预测。结论一律由用户自己配置的模型给出。
- **裁剪后再喂**：原始接口动辄上百条（K线 250 根、frames 上千家），直接塞进上下文
  会把 token 烧光且淹没重点。每个工具在这里做「取最近 N 条 + 关键字段 + 汇总统计」，
  让模型拿到的是能直接推理的密度，而不是原始转储。
- **失败不抛**：任何异常都转成 {"error": ...} 回喂给模型，让它换个工具继续，不中断对话循环。

chat.py / mcp_server.py / debate.py 共用本模块 —— 前两者通过 `chat.TOOLS` /
`chat._exec_tool` 别名取用，所以新增或替换工具只需改这里一处，三条链路自动继承。
"""

from __future__ import annotations

import market
from usdata import fundamentals, indicators, kline as klmod, macro, news as newsmod
from usdata import percentile, quote as qmod, sec

# ——— schema 简写：让 17 个工具定义保持一屏可读 ———

_SYMBOL = {"symbol": {"type": "string", "description": "美股 ticker，如 AAPL / MSFT / NVDA"}}


def _t(name: str, desc: str, props: dict | None = None, required: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {"type": "object", "properties": props or {}, "required": required or []},
        },
    }


def _pick(rows: list[dict], keys: tuple[str, ...] | None, limit: int) -> list[dict]:
    """取前 limit 条（控 token）；keys 为 None 时保留全部字段，只截条数。"""
    head = (rows or [])[:limit]
    if keys is None:
        return [r for r in head if isinstance(r, dict)]
    return [{k: r.get(k) for k in keys} for r in head if isinstance(r, dict)]


TOOLS: list[dict] = [
    # —— 行情与估值 ——
    _t("query_quote", "查美股实时行情：现价/开高低/涨跌幅/成交量/市值。可批量。",
       {"symbols": {"type": "array", "items": {"type": "string"},
                    "description": "ticker 列表，如 ['AAPL','MSFT']"}},
       ["symbols"]),
    _t("query_valuation",
       "查个股估值：PE(TTM) / 前瞻PE / PB / PS / PEG / EV-EBITDA / 股息率 / 市值。",
       _SYMBOL, ["symbol"]),
    _t("query_valuation_percentile",
       "查个股 PE-TTM 的历史估值分位：当前值 + 近五年 20/50/80 分位带 + 当前所处百分位。"
       "判断估值贵贱先用这个。",
       _SYMBOL, ["symbol"]),
    _t("query_analyst", "查分析师一致预期：目标价（均值/最高/最低）、评级、覆盖机构数。",
       _SYMBOL, ["symbol"]),
    _t("query_profile", "查公司概况：所属板块与行业、员工数、国家、官网、业务简介。",
       _SYMBOL, ["symbol"]),

    # —— 价格与技术面 ——
    _t("query_kline",
       "查个股 K 线并附区间统计（起止价、区间涨跌幅、最高/最低、振幅、距高点回撤）。"
       "判断价格位置与趋势用。",
       {**_SYMBOL,
        "period": {"type": "string", "enum": ["1d", "1wk", "1mo"], "description": "周期，默认 1d"},
        "range": {"type": "string", "enum": ["1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"],
                  "description": "回溯区间，默认 1y"}},
       ["symbol"]),
    _t("query_technicals",
       "查技术指标当前值：MA5/20/60、MACD(DIF/DEA/柱)、RSI14、KDJ、布林带上中下轨。",
       _SYMBOL, ["symbol"]),

    # —— 基本面（SEC XBRL）——
    _t("query_financials",
       "查 SEC XBRL 结构化财报趋势：营收 / 净利 / 稀释EPS / 总资产 / 总负债 / 经营现金流，多期。"
       "流量项已统一为单季口径，可直接同比。",
       {**_SYMBOL, "periods": {"type": "integer", "description": "返回多少期，默认 8"}},
       ["symbol"]),
    _t("query_xbrl",
       "查任意 us-gaap XBRL 标签的历史序列（503 项 GAAP 指标里挑一个深挖）。"
       "常用标签：Revenues、NetIncomeLoss、Assets、StockholdersEquity、ResearchAndDevelopmentExpense。",
       {**_SYMBOL,
        "tag": {"type": "string", "description": "us-gaap 标签名，如 ResearchAndDevelopmentExpense"},
        "unit": {"type": "string", "description": "单位，默认 USD；每股类用 USD/shares"}},
       ["symbol", "tag"]),

    # —— 事件与申报 ——
    _t("query_filings",
       "查个股 SEC 申报流（10-K 年报 / 10-Q 季报 / 8-K 重大事项等），返回表单类型、申报日与原文链接。"
       "查风险与重大事项先用这个。",
       {**_SYMBOL,
        "forms": {"type": "array", "items": {"type": "string"},
                  "description": "筛选表单类型，如 ['10-K','8-K']；留空返回全部"},
        "limit": {"type": "integer", "description": "返回条数，默认 20"}},
       ["symbol"]),
    _t("query_fulltext",
       "SEC 申报正文全文检索（覆盖 2001 至今）。用于查某个说法在哪些公司的申报里出现过。",
       {"q": {"type": "string", "description": "检索词；加引号可做精确短语匹配"},
        "forms": {"type": "array", "items": {"type": "string"}, "description": "限定表单类型"},
        "limit": {"type": "integer", "description": "返回条数，默认 20"}},
       ["q"]),
    _t("query_news", "查个股近期新闻（标题 / 来源 / 时间 / 链接）。", _SYMBOL, ["symbol"]),

    # —— 横截面与筛选 ——
    _t("query_screener",
       "全市场横截面筛选：用一个 XBRL 标签一次拿回所有申报公司的该指标，做同业对比或选股。"
       "period 形如 CY2024（年度）或 CY2024Q1I（时点）。返回按数值降序前 50 家。",
       {"tag": {"type": "string", "description": "us-gaap 标签，如 Revenues"},
        "period": {"type": "string", "description": "期间，如 CY2024 或 CY2024Q1I"},
        "unit": {"type": "string", "description": "单位，默认 USD"}},
       ["tag", "period"]),

    # —— 市场与宏观 ——
    _t("query_market",
       "查大盘。scope: indices=美股主要指数(标普/纳指/道指/罗素/VIX) / "
       "sectors=11 个 GICS 板块 ETF 表现 / overview=总览(指数+板块)。",
       {"scope": {"type": "string", "enum": ["indices", "sectors", "overview"],
                  "description": "要查的范围，默认 overview"}}),
    _t("query_yield_curve",
       "查美债收益率曲线（1M~30Y，每日）。附 10Y-2Y 利差（倒挂与否）。看利率环境用。",
       {"days": {"type": "integer", "description": "返回最近多少个交易日，默认 5"}}),
    _t("query_cot",
       "查 CFTC 持仓报告（COT）：各合约的商业/非商业多空持仓。看机构在期货市场的仓位用。",
       {"market": {"type": "string", "description": "合约名关键词，如 S&P 500、GOLD；留空返回最新若干条"},
        "limit": {"type": "integer", "description": "返回条数，默认 10"}}),
    _t("query_earnings_calendar",
       "查财报日历：某日公布财报的公司清单（含 EPS 预期）。",
       {"date": {"type": "string", "description": "日期 YYYY-MM-DD，留空取今天"}}),
]

TOOL_NAMES = [t["function"]["name"] for t in TOOLS]


# ——— 各工具的执行实现（裁剪逻辑集中在这里） ———

def _kline(args: dict):
    symbol = str(args["symbol"])
    period = str(args.get("period") or "1d")
    rng = str(args.get("range") or "1y")
    rows = klmod.kline(symbol, period, rng)
    if not rows:
        return {"error": f"未取到 {symbol} 的 K 线数据"}
    closes = [r["close"] for r in rows]
    highs = [r["high"] for r in rows if r["high"] is not None]
    lows = [r["low"] for r in rows if r["low"] is not None]
    first, last = closes[0], closes[-1]
    stat = {
        "bars": len(rows), "first_close": first, "last_close": last,
        "change_pct": round((last - first) / first * 100, 2) if first else None,
        "highest": max(highs) if highs else None,
        "lowest": min(lows) if lows else None,
    }
    if stat["highest"] and stat["lowest"]:
        stat["amplitude_pct"] = round((stat["highest"] - stat["lowest"]) / stat["lowest"] * 100, 2)
        stat["drawdown_from_high_pct"] = round((last - stat["highest"]) / stat["highest"] * 100, 2)
    # 明细只回最近 30 根，避免长周期请求把上下文撑爆
    return {"summary": stat,
            "recent": _pick(rows[-30:], ("date", "open", "close", "high", "low", "volume"), 30)}


def _technicals(args: dict):
    """技术指标只回**当前值**，不回整条序列——模型要的是「现在处在什么位置」，
    几百个中间值除了烧 token 没有别的作用。"""
    symbol = str(args["symbol"])
    rows = klmod.kline(symbol, "1d", "1y")
    if len(rows) < 60:
        return {"error": f"{symbol} K 线样本不足（{len(rows)} 根），无法计算指标"}
    closes = [r["close"] for r in rows]
    highs = [r["high"] if r["high"] is not None else r["close"] for r in rows]
    lows = [r["low"] if r["low"] is not None else r["close"] for r in rows]

    def last(seq):
        v = seq[-1] if seq else None
        return round(v, 4) if isinstance(v, (int, float)) else None

    m = indicators.macd(closes)
    k = indicators.kdj(highs, lows, closes)
    b = indicators.boll(closes, 20)
    return {
        "as_of": rows[-1]["date"], "close": closes[-1],
        "ma5": last(indicators.sma(closes, 5)),
        "ma20": last(indicators.sma(closes, 20)),
        "ma60": last(indicators.sma(closes, 60)),
        "macd_dif": last(m["dif"]), "macd_dea": last(m["dea"]), "macd_hist": last(m["hist"]),
        "rsi14": last(indicators.rsi(closes, 14)),
        "kdj_k": last(k["k"]), "kdj_d": last(k["d"]), "kdj_j": last(k["j"]),
        "boll_lower": last(b["lower"]), "boll_mid": last(b["mid"]), "boll_upper": last(b["upper"]),
    }


def _financials(args: dict):
    periods = max(2, min(int(args.get("periods") or 8), 20))
    trend = sec.financial_trend(str(args["symbol"]), periods)
    # 只留模型要看的字段，去掉 fy/fp/filed 这些元信息，省一半 token
    return {name: _pick(rows, ("end", "val", "form"), periods) for name, rows in trend.items()}


def _screener(args: dict):
    rows = sec.frames(str(args["tag"]), str(args["period"]), str(args.get("unit") or "USD"))
    if not rows:
        return {"error": "该标签/期间无数据（检查 period 格式：年度用 CY2024，时点用 CY2024Q1I）"}
    top = sorted(rows, key=lambda x: x["val"], reverse=True)[:50]
    return {"total_companies": len(rows), "showing": len(top), "top": top}


def _yield_curve(args: dict):
    days = max(1, min(int(args.get("days") or 5), 60))
    rows = macro.yield_curve(limit=days)
    if not rows:
        return {"error": "未取到美债收益率曲线"}
    for r in rows:  # 10Y-2Y 是最常看的衰退指标，直接算好，别让模型自己减
        t2, t10 = r.get("2y"), r.get("10y")
        r["spread_10y_2y"] = round(t10 - t2, 2) if t2 is not None and t10 is not None else None
    return {"unit": "%", "note": "spread_10y_2y 为负即收益率曲线倒挂", "rows": rows}


def _cot(args: dict):
    limit = max(1, min(int(args.get("limit") or 10), 50))
    rows = macro.cot(limit=limit, market_contains=args.get("market") or None)
    return _pick(rows, ("report_date_as_yyyy_mm_dd", "contract_market_name",
                        "comm_positions_long_all", "comm_positions_short_all",
                        "noncomm_positions_long_all", "noncomm_positions_short_all"), limit)


def _market(args: dict):
    scope = str(args.get("scope") or "overview")
    if scope == "indices":
        return market.get_indices()
    if scope == "sectors":
        return market.get_sector_etfs()
    return market.get_overview()


# name -> 执行函数。绝大多数是「调 usdata + 裁剪」，复杂的抽成上面的私有函数。
_HANDLERS = {
    "query_quote": lambda a: qmod.quotes([str(s) for s in a.get("symbols", [])]),
    "query_valuation": lambda a: fundamentals.valuation(str(a["symbol"])),
    "query_valuation_percentile": lambda a: percentile.pe_percentile(str(a["symbol"]), 5),
    "query_analyst": lambda a: fundamentals.analyst(str(a["symbol"])),
    "query_profile": lambda a: fundamentals.profile(str(a["symbol"])),
    "query_kline": _kline,
    "query_technicals": _technicals,
    "query_financials": _financials,
    "query_xbrl": lambda a: sec.concept(str(a["symbol"]), str(a["tag"]),
                                        str(a.get("unit") or "USD"), 12),
    "query_filings": lambda a: sec.filings(str(a["symbol"]), a.get("forms"),
                                           max(1, min(int(a.get("limit") or 20), 50))),
    "query_fulltext": lambda a: sec.fulltext_search(str(a["q"]), a.get("forms"),
                                                    max(1, min(int(a.get("limit") or 20), 50))),
    "query_screener": _screener,
    "query_news": lambda a: newsmod.news(str(a["symbol"]), 15),
    "query_market": _market,
    "query_yield_curve": _yield_curve,
    "query_cot": _cot,
    "query_earnings_calendar": lambda a: _pick(
        macro.earnings_calendar(a.get("date") or None),
        ("symbol", "name", "time", "eps_forecast"), 60),
}


def exec_tool(name: str, args: dict):
    """执行工具，返回可序列化结果（失败返回 error 字段，不抛）。"""
    fn = _HANDLERS.get(name)
    if fn is None:
        return {"error": f"未知工具 {name}"}
    try:
        return fn(args or {})
    except KeyError as e:
        return {"error": f"{name} 缺少必填参数 {e}"}
    except Exception as e:  # noqa: BLE001 — 工具错误回喂给模型，不中断循环
        return {"error": f"{name} 执行失败：{e}"}
