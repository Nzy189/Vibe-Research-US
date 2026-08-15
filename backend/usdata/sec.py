"""SEC EDGAR —— ticker→CIK 映射与申报流。

EDGAR 的 submissions 是「列式」结构：form / filingDate / accessionNumber 各是一个
等长数组，靠下标对齐，而不是一条条的对象。解析时必须按最短数组长度遍历，
否则某个数组比别的短就会 IndexError。

CIK 有两种写法：JSON 里是十位补零（0000320193），Archives 路径里是去零的（320193）。
两处混用会 404，故在 _archive_url 里显式转换。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from .http import sec_get

_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
_ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data"

_ticker_map: dict[str, str] | None = None      # ticker → 10 位 CIK，进程内缓存


def _load_ticker_map() -> dict[str, str]:
    """SEC 全量 ticker→CIK 映射（约 1 万条）。整个进程只拉一次。"""
    global _ticker_map
    if _ticker_map is not None:
        return _ticker_map
    r = sec_get(_TICKERS_URL)
    r.raise_for_status()
    data = r.json() or {}
    out: dict[str, str] = {}
    # 结构是 {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}, ...}
    for row in data.values():
        if not isinstance(row, dict):
            continue
        t, cik = row.get("ticker"), row.get("cik_str")
        if t and cik is not None:
            out[str(t).upper()] = str(cik).zfill(10)
    _ticker_map = out
    return out


def cik_for(ticker: str) -> str | None:
    """ticker → 10 位补零 CIK。查不到返回 None。"""
    return _load_ticker_map().get((ticker or "").strip().upper())


def _archive_url(cik10: str, accession: str, doc: str) -> str:
    return (f"{_ARCHIVE_BASE}/{int(cik10)}/"
            f"{accession.replace('-', '')}/{doc}")


def parse_filings(raw: dict, forms: list[str] | None, limit: int) -> list[dict]:
    """submissions 响应 → 申报列表。forms 为 None 时不过滤。"""
    recent = (((raw or {}).get("filings") or {}).get("recent") or {})
    form_list = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accs = recent.get("accessionNumber") or []
    docs = recent.get("primaryDocument") or []
    descs = recent.get("primaryDocDescription") or []
    if not form_list:
        return []
    cik10 = str((raw or {}).get("cik") or "0").zfill(10)
    want = {f.upper() for f in forms} if forms else None

    n = min(len(form_list), len(dates), len(accs), len(docs))
    out = []
    for i in range(n):
        form = form_list[i]
        if want and str(form).upper() not in want:
            continue
        out.append({
            "form": form,
            "filed": dates[i],
            "accession": accs[i],
            "title": descs[i] if i < len(descs) else form,
            "url": _archive_url(cik10, accs[i], docs[i]),
        })
        if len(out) >= limit:
            break
    return out


def filings(ticker: str, forms: list[str] | None = None,
            limit: int = 20) -> list[dict]:
    """取个股近期 SEC 申报。常用 forms：['10-K','10-Q','8-K']。"""
    cik = cik_for(ticker)
    if not cik:
        return []
    r = sec_get(_SUBMISSIONS_URL.format(cik=cik))
    r.raise_for_status()
    return parse_filings(r.json(), forms, limit)


# ---------------------------------------------------------------------------
# XBRL —— 结构化财务数据与全市场横截面
# ---------------------------------------------------------------------------

_CONCEPT_URL = ("https://data.sec.gov/api/xbrl/companyconcept/"
                "CIK{cik}/us-gaap/{tag}.json")
_FRAMES_URL = "https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/{unit}/{period}.json"

# 长期基本面关注的六项。tag 用 us-gaap 标准标签；不同公司可能用别名，
# 故每项给一组候选，取第一个有数据的。
_TREND_TAGS = {
    "revenue": ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"),
    "net_income": ("NetIncomeLoss",),
    "eps_diluted": ("EarningsPerShareDiluted",),
    "assets": ("Assets",),
    "liabilities": ("Liabilities",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
}
_TREND_UNITS = {"eps_diluted": "USD/shares"}


def parse_concept(raw: dict, unit: str = "USD", limit: int = 12) -> list[dict]:
    """companyconcept 响应 → 按报告期降序、去重的序列。

    同一报告期会在多份申报里重复出现（10-K 报一次，之后的 10-Q 比较期再报一次）。
    按 end 去重、保留 filed 最早的那条（首次正式披露），否则趋势序列会有重复点。
    """
    rows = ((raw or {}).get("units") or {}).get(unit) or []
    by_end: dict[str, dict] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        end, val = r.get("end"), r.get("val")
        if not end or not isinstance(val, (int, float)) or isinstance(val, bool):
            continue
        prev = by_end.get(end)
        if prev is None or str(r.get("filed") or "") < str(prev.get("filed") or ""):
            by_end[end] = {
                "end": end, "start": r.get("start"), "val": val, "fy": r.get("fy"),
                "fp": r.get("fp"), "form": r.get("form"), "filed": r.get("filed"),
            }
    out = sorted(by_end.values(), key=lambda x: x["end"], reverse=True)
    return out[:limit]


def _period_days(row: dict) -> int | None:
    """报告期跨度天数。缺 start 或日期不合法返回 None。"""
    start, end = row.get("start"), row.get("end")
    if not start or not end:
        return None
    try:
        s = datetime.strptime(str(start), "%Y-%m-%d")
        e = datetime.strptime(str(end), "%Y-%m-%d")
    except ValueError:
        return None
    return (e - s).days


def quarterly_only(rows: list[dict]) -> list[dict]:
    """只保留季度口径的条目，剔除年报与半年报。

    ⚠️ 这一步是必须的，不是优化：EDGAR 的 companyconcept 把同一标签的年报(FY)与
    季报(Q1~Q4)混在一个数组里，且年报的 end 与 Q4 相同。直接滚动四期求和会把年度值
    也算进去，TTM EPS 虚高数倍 → 算出来的 PE 只有真实值的四成左右（实测 AAPL
    13.89 vs 真实 35.08），而且不会报错，是静默的错误结论。

    判据用报告期跨度（80~100 天）而非 fp 字段：fp 在部分公司填得不规范，
    跨度是硬事实。缺 start 无法判断的条目保守保留。
    """
    out = []
    for r in rows:
        days = _period_days(r)
        if days is None or 80 <= days <= 100:
            out.append(r)
    return out


def merge_series(series_list: list[list[dict]], limit: int = 12) -> list[dict]:
    """合并多个候选标签的序列，按报告期去重后降序取前 limit 期。

    ⚠️ 同样是必须的：公司会更换 XBRL 标签（Apple 2018 年后把 Revenues 换成
    RevenueFromContractWithCustomerExcludingAssessedTax）。若按「取第一个非空标签」
    的写法，旧标签因为还留着 2018 年的历史数据而永远命中，新数据一辈子取不到。
    合并两边才能拿到完整且最新的序列。
    """
    by_end: dict[str, dict] = {}
    for series in series_list:
        for r in series or []:
            end = r.get("end")
            if not end:
                continue
            by_end.setdefault(end, r)      # 先到先得：候选标签按优先级传入
    return sorted(by_end.values(), key=lambda x: x["end"], reverse=True)[:limit]


def concept(ticker: str, tag: str, unit: str = "USD",
            limit: int = 12) -> list[dict]:
    """取单个 XBRL 标签的历史序列。标签不存在返回空列表，不抛。"""
    cik = cik_for(ticker)
    if not cik:
        return []
    r = sec_get(_CONCEPT_URL.format(cik=cik, tag=tag))
    if r.status_code == 404:      # 该公司没报这个标签，属正常
        return []
    r.raise_for_status()
    return parse_concept(r.json(), unit, limit)


def _derive_standalone_quarters(rows: list[dict]) -> list[dict]:
    """从累计(YTD)报告期序列推算独立单季数值。

    10-Q 通常只披露财年累计数（Q1 / H1 / 9M），经 quarterly_only 过滤后流量类
    序列只剩 Q1 单季数据，其余季度全部被剔除（跨度 180+ / 270+ 天不符合 80~100 天窗口）。

    本函数在同一财年内，按 end 日期升序遍历累计期，用相邻两期的 val 差值推算独立单季：
      Q1 standalone = Q1 val          (span ~90 天，本身就是独立单季)
      Q2 standalone = H1 val − Q1 val (Q2 = 半年累计 − Q1)
      Q3 standalone = 9M val − H1 val (Q3 = 九个月累计 − 半年累计)

    Q4 不在本函数范围内：10-K 的 FY 条目 end 与 9M 相同，会被 merge_series 去重丢掉。
    后续增强可保留 FY 条目再推 Q4 = FY − 9M。

    约束（任一不满足则跳过该期，不硬插）：
    - 只处理有 start 且跨度 > 100 天的条目（累计期；Q1 本身 span ~90 天也会被纳入）
    - fy 字段必须有效（用于按财年分组，跨年不能减）
    - 差值必须为正（累计值应单调递增；若下降说明数据异常，留空比给错值更负责）
    """
    # 年度条目(span > 300)不参与推算；Q1 单季(span ~90)直接纳入结果
    cumul = [r for r in rows if _period_days(r) is not None and _period_days(r) <= 300]
    if not cumul:
        return rows          # 全是没有 start 的存量类，原样返回

    by_fy: dict[int, list[dict]] = defaultdict(list)
    for r in cumul:
        fy = r.get("fy")
        if isinstance(fy, (int, float)) and not isinstance(fy, bool):
            by_fy[int(fy)].append(r)

    out: list[dict] = []
    for fy in sorted(by_fy.keys(), reverse=True):
        entries = sorted(by_fy[fy], key=lambda x: x["end"])
        prev_val = 0.0
        for e in entries:
            standalone = float(e["val"]) - prev_val
            if standalone > 0:
                out.append({
                    "end": e["end"], "start": e["start"], "val": standalone,
                    "fy": fy, "fp": e.get("fp"), "form": e.get("form"),
                    "filed": e.get("filed"), "_derived": True,
                })
            prev_val = float(e["val"])

    return sorted(out, key=lambda x: x["end"], reverse=True)


def financial_trend(ticker: str, limit: int = 8) -> dict:
    """六项核心财务指标的多期趋势。某项取不到就是空列表，不影响其余。

    三处口径处理缺一不可：
    - 候选标签全部拉取后合并（见 merge_series），不能取第一个非空就收手。
    - 存量类指标（资产/负债）没有 start，走 quarterly_only 原样保留（它对无 start
      的条目直接放行）。
    - 流量类指标（营收/净利/经营现金流/EPS）**不能先 quarterly_only 再推算**：
      quarterly_only 只保留 80~100 天跨度的条目，会把 _derive_standalone_quarters
      需要拿来相减的 H1/9M 累计期条目提前滤掉，导致函数拿到手的只剩 Q1、什么都推不出来
      （曾经这样写过，AAPL 八期全是 12 月季、标着 `_derived: True` 但实际是空转——
      用真实数据验证时才发现）。正确顺序是让 _derive_standalone_quarters 直接吃合并后
      的原始序列，它自己按跨度剔除年报（>300 天）、只对同财年内的累计期做相邻差分。

    Q4 仍缺失：10-K 的 FY 条目 end 与 9M 相同，merge_series 去重时把它丢了，
    后续增强可保留 FY 条目推 Q4 = FY − 9M。
    """
    FLOW_METRICS = {"revenue", "net_income", "eps_diluted", "operating_cash_flow"}
    out: dict[str, list[dict]] = {}
    for name, tags in _TREND_TAGS.items():
        unit = _TREND_UNITS.get(name, "USD")
        # 多拉一些再合并截断，避免某个标签的旧数据占满 limit 把新数据挤掉
        if name in FLOW_METRICS:
            series = [concept(ticker, tag, unit, limit * 4) for tag in tags]
            merged = merge_series(series, limit * 4)
            merged = _derive_standalone_quarters(merged)
        else:
            series = [quarterly_only(concept(ticker, tag, unit, limit * 4)) for tag in tags]
            merged = merge_series(series, limit)
        out[name] = merged[:limit]
    return out


def frames(tag: str, period: str, unit: str = "USD") -> list[dict]:
    """全市场横截面：一个标签一次拿回所有申报公司。period 形如 'CY2024Q1I' 或 'CY2023'。

    ⚠️ 单次响应可能上千条（实测 1,842~5,309 家），调用方自行筛选与截断。
    """
    r = sec_get(_FRAMES_URL.format(tag=tag, unit=unit, period=period))
    if r.status_code == 404:
        return []
    r.raise_for_status()
    rows = (r.json() or {}).get("data") or []
    out = []
    for x in rows:
        if not isinstance(x, dict):
            continue
        val = x.get("val")
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            out.append({"cik": x.get("cik"), "name": x.get("entityName"), "val": val})
    return out


# ---------------------------------------------------------------------------
# 全文检索 —— EDGAR FTS，覆盖 2001 至今的申报正文
# ---------------------------------------------------------------------------

_FTS_URL = "https://efts.sec.gov/LATEST/search-index"


def parse_fulltext(raw: dict, limit: int) -> list[dict]:
    """FTS 响应 → 命中列表。

    _id 的格式是 '<accession>:<主文档名>'，需要拆开才能拼出可访问的 Archives 链接。
    """
    hits = ((raw or {}).get("hits") or {}).get("hits") or []
    out = []
    for h in hits[:limit]:
        if not isinstance(h, dict):
            continue
        raw_id = str(h.get("_id") or "")
        accession, _, doc = raw_id.partition(":")
        src = h.get("_source") or {}
        forms = src.get("root_forms") or []
        names = src.get("display_names") or []
        ciks = src.get("ciks") or []
        out.append({
            "accession": accession,
            "doc": doc,
            "form": forms[0] if forms else None,
            "filed": src.get("file_date"),
            "company": names[0] if names else None,
            "cik": ciks[0] if ciks else None,
        })
    return out


def fulltext_search(q: str, forms: list[str] | None = None,
                    limit: int = 20) -> list[dict]:
    """申报正文全文检索（2001 至今）。q 用引号包裹可做精确短语匹配。"""
    params = {"q": q}
    if forms:
        params["forms"] = ",".join(forms)
    r = sec_get(_FTS_URL, params=params)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return parse_fulltext(r.json(), limit)
