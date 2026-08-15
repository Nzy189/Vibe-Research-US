"""SEC EDGAR —— ticker→CIK 映射与申报流。

EDGAR 的 submissions 是「列式」结构：form / filingDate / accessionNumber 各是一个
等长数组，靠下标对齐，而不是一条条的对象。解析时必须按最短数组长度遍历，
否则某个数组比别的短就会 IndexError。

CIK 有两种写法：JSON 里是十位补零（0000320193），Archives 路径里是去零的（320193）。
两处混用会 404，故在 _archive_url 里显式转换。
"""

from __future__ import annotations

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
                "end": end, "val": val, "fy": r.get("fy"),
                "fp": r.get("fp"), "form": r.get("form"), "filed": r.get("filed"),
            }
    out = sorted(by_end.values(), key=lambda x: x["end"], reverse=True)
    return out[:limit]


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


def financial_trend(ticker: str, limit: int = 8) -> dict:
    """六项核心财务指标的多期趋势。某项取不到就是空列表，不影响其余。"""
    out: dict[str, list[dict]] = {}
    for name, tags in _TREND_TAGS.items():
        unit = _TREND_UNITS.get(name, "USD")
        rows: list[dict] = []
        for tag in tags:
            rows = concept(ticker, tag, unit, limit)
            if rows:
                break
        out[name] = rows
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
