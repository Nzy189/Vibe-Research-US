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
