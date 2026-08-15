"""Vibe-Research 后端 —— 美股数据层 HTTP 接口（FastAPI）。

端点全部在 /api 下，前端 vite 代理 /api → localhost:8900。
只读、无状态、按用户传入代码返回客观数据。不预置标的、不建议。

启动：
    uvicorn app:app --host 127.0.0.1 --port 8900
"""

from __future__ import annotations

import json
import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

import chat as chat_layer
import cli_runtime
import debate as debate_layer
import debate_history
import newsradar
import portfolio as pf
import market
import myreports as mr
import reflection as reflect_layer
import tools
from usdata import fundamentals, kline as uskline, macro, news as usnews
from usdata import percentile, quote as usquote, sec


from version import read_version

__version__ = read_version()

app = FastAPI(title="Vibe-Research API", version=__version__)

# 每半小时后台刷新持仓数据
pf.start_scheduler(1800)

# CORS：默认放开（本地自托管友好）；公网部署时用 VR_ALLOW_ORIGINS 收紧成白名单。
#   例：VR_ALLOW_ORIGINS="https://myhost"  （逗号分隔多个）
_ORIGINS = [o.strip() for o in os.environ.get("VR_ALLOW_ORIGINS", "*").split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_ORIGINS,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# 可选鉴权：设了 VR_API_KEY 就要求所有 /api/* 带 `Authorization: Bearer <key>`
#   （本地自托管不设=开放；公网部署务必设，否则别人能读你的持仓/调你的后端）。
_API_KEY = os.environ.get("VR_API_KEY", "").strip()


@app.middleware("http")
async def _require_api_key(request: Request, call_next):
    if (
        _API_KEY
        and request.method != "OPTIONS"
        and request.url.path.startswith("/api/")
        and request.url.path != "/api/health"
    ):
        if request.headers.get("authorization", "") != f"Bearer {_API_KEY}":
            return JSONResponse({"detail": "未授权：缺少或错误的 API Key（VR_API_KEY）"}, status_code=401)
    return await call_next(request)

# 美股 ticker：字母为主，允许 .（BRK.B）与 -（BRK-B）以及指数的 ^（^GSPC）。
# 收紧到白名单而不是放行任意字符串——这些值会拼进上游 URL，放任等于开了注入面。
_TICKER_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-^")


def _validate_symbol(symbol: str) -> str:
    s = (symbol or "").strip().upper()
    if not s or len(s) > 12 or not set(s) <= _TICKER_CHARS:
        raise HTTPException(400, f"无效的美股代码「{symbol}」")
    return s


def _validate_symbols(symbols: str) -> list[str]:
    lst = [_validate_symbol(x) for x in (symbols or "").split(",") if x.strip()]
    if not lst:
        raise HTTPException(400, "至少要传一个美股代码")
    if len(lst) > 50:
        raise HTTPException(400, "一次最多查 50 只")
    return lst


@app.get("/api/health")
def health():
    return {"ok": True, "service": "vibe-research-api", "version": __version__}


class LLMConfig(BaseModel):
    provider: str = ""       # cli-* = 订阅接入（调本机 CLI）；其余 = API 接入
    baseURL: str = ""        # 订阅接入时留空
    apiKey: str = ""         # 订阅接入时留空
    model: str


class ChatReq(BaseModel):
    messages: list[dict]
    context: str = ""
    llm: LLMConfig


@app.post("/api/chat")
def chat(req: ChatReq):
    """系统 AI 对话，**流式** NDJSON（每行一个事件 {type: tool|delta|done|error}）。

    - API 接入：OpenAI 兼容 function-calling，边流答案边推工具调用事件。
    - 订阅接入（provider=cli-*）：调本机已登录的 CLI，stdout 边出边流（数据靠 context）。
    配置错误（缺 key / 未装 CLI）走 HTTP 400；运行时错误走流内 error 事件。用户配置随请求传入，后端不持久化。
    """
    if not req.messages:
        raise HTTPException(400, "messages 不能为空")
    if not req.llm.model:
        raise HTTPException(400, "缺少模型配置，请先在「接入 AI」里选择")

    is_cli = req.llm.provider.startswith("cli-")
    if is_cli:
        kind = req.llm.provider[4:]
        if not cli_runtime.detect_cli(kind):
            raise HTTPException(400, f"未检测到「{kind}」对应的本机命令。请先安装并登录该 CLI，或改用「API 接入」。")
    elif not req.llm.apiKey or not req.llm.baseURL:
        raise HTTPException(400, "缺少 Base URL 或 API Key，请先在「接入 AI」里填写")

    cfg = req.llm.model_dump()

    def gen():
        try:
            events = (chat_layer.run_chat_cli_stream if is_cli else chat_layer.run_chat_stream)(cfg, req.messages, req.context)
            for ev in events:
                yield json.dumps(ev, ensure_ascii=False) + "\n"
        except Exception as e:  # noqa: BLE001 — 运行时错误以流内事件上报，不中断连接
            yield json.dumps({"type": "error", "message": f"对话失败：{e}"}, ensure_ascii=False) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


def _check_llm(llm: LLMConfig) -> dict:
    """校验模型配置并返回 cfg（chat / debate / reflect 三个流式端点共用）。

    配置问题走 HTTP 400（前端能弹提示引导去「接入 AI」页），运行时错误留给流内 error 事件。
    """
    if not llm.model:
        raise HTTPException(400, "缺少模型配置，请先在「接入 AI」里选择")
    if llm.provider.startswith("cli-"):
        kind = llm.provider[4:]
        if not cli_runtime.detect_cli(kind):
            raise HTTPException(400, f"未检测到「{kind}」对应的本机命令。请先安装并登录该 CLI，或改用「API 接入」。")
    elif not llm.apiKey or not llm.baseURL:
        raise HTTPException(400, "缺少 Base URL 或 API Key，请先在「接入 AI」里填写")
    return llm.model_dump()


def _ndjson(events):
    """把事件生成器包成 NDJSON 流；运行时异常转成流内 error 事件，不中断连接。"""
    def gen():
        try:
            for ev in events():
                yield json.dumps(ev, ensure_ascii=False) + "\n"
        except Exception as e:  # noqa: BLE001
            yield json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


class DebateReq(BaseModel):
    code: str
    rounds: int = 1
    llm: LLMConfig


@app.post("/api/debate")
def debate(req: DebateReq):
    """多空辩论：后端先拉客观事实底稿，再让多方 / 空方 / 中立主持依次发言，**流式** NDJSON。

    刻意不产出买卖结论——终点是「分歧点 + 验证清单」，判断留给用户自己。
    """
    code = _validate_symbol(req.code)
    cfg = _check_llm(req.llm)
    rounds = 2 if req.rounds >= 2 else 1
    return _ndjson(lambda: debate_layer.run_debate_stream(cfg, code, rounds))


@app.get("/api/debates")
def debates_list():
    """辩论历史摘要列表（按时间倒序）。按股票/时间筛选交给前端做——
    记录量级不大，没必要为此在后端加查询参数。"""
    return {"data": debate_history.list_debates()}


@app.get("/api/debates/{debate_id}")
def debates_get(debate_id: str):
    hit = debate_history.get_debate(debate_id)
    if hit is None:
        raise HTTPException(404, f"未找到辩论记录「{debate_id}」")
    return {"data": hit}


@app.delete("/api/debates/{debate_id}")
def debates_delete(debate_id: str):
    return {"data": {"ok": debate_history.delete_debate(debate_id)}}


class ReflectReq(BaseModel):
    source: str
    title: str = ""
    llm: LLMConfig


@app.post("/api/reflect")
def reflect(req: ReflectReq):
    """反思：对一段已写好的分析做推理审计（哪些有数据支撑、最脆弱一环、验证清单），流式 NDJSON。"""
    if not (req.source or "").strip():
        raise HTTPException(400, "source 不能为空")
    cfg = _check_llm(req.llm)
    return _ndjson(lambda: reflect_layer.run_reflection_stream(cfg, req.source, req.title))


class HoldingIn(BaseModel):
    code: str
    shares: float
    cost: float


@app.get("/api/portfolio")
def portfolio_get():
    """持仓 + 实时盈亏（浮动盈亏红涨绿跌）。"""
    try:
        return {"data": pf.get_portfolio()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"持仓读取异常：{e}") from e


@app.post("/api/portfolio/holding")
def portfolio_add(h: HoldingIn):
    """加一笔持仓（同代码按加权平均成本合并）。存本地，不上传。"""
    code = (h.code or "").strip()
    if not code.isdigit() or len(code) != 6:
        raise HTTPException(400, "代码必须是 6 位数字")
    if h.shares <= 0:
        raise HTTPException(400, "数量必须大于 0")
    # 成本价不限正负：融券 / 返息 / 摊薄后为负成本等情形按结果计算，用户想怎么输就怎么输。
    return {"data": pf.add_holding(code, h.shares, h.cost)}


@app.delete("/api/portfolio/holding")
def portfolio_remove(code: str = Query(...)):
    return {"data": pf.remove_holding(code.strip())}


# ---- 我的研报（用户上传自己的研报，存本地、不上传、不进开源仓库）----

class ReportIn(BaseModel):
    name: str
    content_b64: str


@app.get("/api/myreports")
def myreports_list():
    return {"data": mr.list_reports()}


@app.post("/api/myreports")
def myreports_upload(r: ReportIn):
    """上传一份研报（base64）→ 存本地 + 按文件名自动打行业标签。"""
    try:
        return {"data": mr.save_report(r.name, r.content_b64)}
    except mr.ReportError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/myreports/file/{rid}")
def myreports_file(rid: str):
    """下载/预览某份研报原文件。"""
    hit = mr.report_path(rid)
    if not hit:
        raise HTTPException(404, "研报不存在")
    path, name = hit
    return FileResponse(str(path), filename=name)


@app.delete("/api/myreports/{rid}")
def myreports_delete(rid: str):
    return {"data": {"ok": mr.delete_report(rid)}}


class CloseIn(BaseModel):
    code: str
    date: str
    price: float
    shares: float
    cost: float


@app.post("/api/portfolio/close")
def portfolio_close(c: CloseIn):
    """记一笔已清仓（已实现盈亏）。存本地。"""
    code = (c.code or "").strip()
    if not code.isdigit() or len(code) != 6:
        raise HTTPException(400, "代码必须是 6 位数字")
    if c.price <= 0 or c.shares <= 0:
        raise HTTPException(400, "清仓价与股数必须大于 0")
    # 买入成本不限正负（同持仓录入）：按 (清仓价 - 成本) × 股数 的结果计算已实现盈亏。
    date = (c.date or "").strip()
    if not date:
        raise HTTPException(400, "请填清仓日期")
    from datetime import datetime
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(400, "清仓日期格式应为 YYYY-MM-DD") from None
    return {"data": pf.close_position(code, date, c.price, c.shares, c.cost)}


@app.delete("/api/portfolio/close")
def portfolio_close_remove(index: int = Query(...)):
    return {"data": pf.remove_closed(index)}


@app.post("/api/portfolio/refresh")
def portfolio_refresh():
    """手动刷新：立即重拉行情算盈亏。"""
    try:
        return {"data": pf.get_portfolio()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"刷新失败：{e}") from e


@app.get("/api/radar")
def radar():
    """资讯雷达：12 赛道公开 RSS 资讯（读缓存，无缓存返回赛道骨架）。"""
    try:
        return {"data": newsradar.get_radar(force=False)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"资讯雷达异常：{e}") from e


@app.post("/api/radar/refresh")
def radar_refresh():
    """强制重抓全部 RSS 源（耗时约 20-40s），更新缓存。"""
    try:
        return {"data": newsradar.fetch_radar()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"资讯雷达刷新失败：{e}") from e


@app.get("/api/market/overview")
def market_overview():
    """市场情绪 + 板块资金流（板块/大盘级，全站共享缓存 5 分钟）。"""
    try:
        return {"data": market.get_overview()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"市场总览异常：{e}") from e


@app.get("/api/market/indices")
def market_indices():
    """美股主要指数（标普500 / 纳斯达克 / 道指 / 罗素2000 / VIX）。缓存 5 分钟。"""
    try:
        return {"data": market.get_indices()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"指数行情异常：{e}") from e


@app.get("/api/market/sectors")
def market_sectors():
    """11 只 GICS 板块 ETF 当日表现，按涨跌幅降序。缓存 5 分钟。"""
    try:
        return {"data": market.get_sector_etfs()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"板块表现异常：{e}") from e


@app.get("/api/quote")
def quote(symbols: str = Query(..., description="逗号分隔的 ticker，如 AAPL,MSFT")):
    """实时行情：现价/开高低/涨跌幅/成交量/市值/币种。"""
    lst = _validate_symbols(symbols)
    try:
        return {"data": usquote.quotes(lst)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"行情异常：{e}") from e


@app.get("/api/valuation")
def valuation(symbol: str = Query(..., min_length=1, max_length=12)):
    """估值倍数：PE(TTM) / 前瞻PE / PB / PS / PEG / EV-EBITDA / 股息率 / 市值。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": fundamentals.valuation(s)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"估值查询异常：{e}") from e


@app.get("/api/valuation/percentile")
def valuation_percentile(symbol: str = Query(..., min_length=1, max_length=12)):
    """PE-TTM 五年历史分位：当前值 + 20/50/80 分位带 + 所处百分位（自算，美股无现成接口）。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": percentile.pe_percentile(s, 5)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"估值分位异常：{e}") from e


@app.get("/api/analyst")
def analyst(symbol: str = Query(..., min_length=1, max_length=12)):
    """分析师一致预期：目标价（均值/最高/最低）、评级、覆盖机构数。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": fundamentals.analyst(s)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"分析师预期异常：{e}") from e


@app.get("/api/profile")
def profile(symbol: str = Query(..., min_length=1, max_length=12)):
    """公司概况：板块 / 行业 / 员工数 / 国家 / 官网 / 业务简介。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": fundamentals.profile(s)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"公司概况异常：{e}") from e


@app.get("/api/kline")
def kline(symbol: str = Query(..., min_length=1, max_length=12),
          period: str = Query("1d"), range: str = Query("1y")):
    """历史 K 线（Yahoo chart，美股可回溯 1984）。period=1d/1wk/1mo。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": uskline.kline(s, period, range)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"K 线异常：{e}") from e


@app.get("/api/technicals")
def technicals(symbol: str = Query(..., min_length=1, max_length=12)):
    """技术指标当前值：MA5/20/60、MACD、RSI14、KDJ、布林带。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": tools.exec_tool("query_technicals", {"symbol": s})}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"技术指标异常：{e}") from e


@app.get("/api/financials")
def financials(symbol: str = Query(..., min_length=1, max_length=12),
               periods: int = Query(8, ge=2, le=20)):
    """SEC XBRL 财务趋势：营收/净利/EPS/资产/负债/经营现金流，流量项已统一单季口径。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": sec.financial_trend(s, periods)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"财务数据异常：{e}") from e


@app.get("/api/filings")
def filings(symbol: str = Query(..., min_length=1, max_length=12),
            forms: str = Query("", description="逗号分隔，如 10-K,8-K；留空返回全部"),
            limit: int = Query(20, ge=1, le=50)):
    """SEC 申报流：表单类型 / 申报日 / 原文链接。"""
    s = _validate_symbol(symbol)
    form_list = [f.strip() for f in forms.split(",") if f.strip()] or None
    try:
        return {"data": sec.filings(s, form_list, limit)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"SEC 申报异常：{e}") from e


@app.get("/api/news")
def news(symbol: str = Query(..., min_length=1, max_length=12)):
    """个股近期新闻（标题 / 来源 / 时间 / 链接）。"""
    s = _validate_symbol(symbol)
    try:
        return {"data": usnews.news(s, 15)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"新闻异常：{e}") from e


@app.get("/api/macro/yield-curve")
def macro_yield_curve(days: int = Query(30, ge=1, le=90)):
    """美债收益率曲线（1M~30Y），附 10Y-2Y 利差。"""
    try:
        return {"data": tools.exec_tool("query_yield_curve", {"days": days})}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"美债曲线异常：{e}") from e


@app.get("/api/macro/earnings-calendar")
def macro_earnings_calendar(date: str = Query("", description="YYYY-MM-DD，留空取今天")):
    """财报日历：某日公布财报的公司清单（含 EPS 预期）。"""
    try:
        return {"data": macro.earnings_calendar(date.strip() or None)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"财报日历异常：{e}") from e
