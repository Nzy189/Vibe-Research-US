"""估值历史分位 —— 美股无免费的现成分位接口，自算。

做法：历史日线收盘价 ÷ 对应时点的 TTM EPS = 逐日 PE，再求当前值在该分布中的位置。
EPS 用 SEC XBRL 的稀疏季度点，按日期「向前填充」到每个交易日
（某日的 TTM EPS = 该日之前最近一次已披露的四个季度之和）。

⚠️ 这是近似：真实 TTM EPS 的切换点是财报披露日而非报告期末，此处用 filed 日期对齐，
已是免费数据能做到的最好精度。
"""

from __future__ import annotations

from .kline import kline
from .sec import concept, quarterly_only

_RANGE_BY_YEARS = {1: "1y", 2: "2y", 5: "5y", 10: "10y"}


def percentile_of(series: list[float], current: float) -> float | None:
    """current 在 series 中的百分位（0~100）。序列为空返回 None。"""
    if not series:
        return None
    below = sum(1 for x in series if x < current)
    return round(below / len(series) * 100, 2)


def _quantile(sorted_vals: list[float], q: float) -> float:
    """线性插值分位数。sorted_vals 必须已升序且非空。"""
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def bands(series: list[float]) -> dict:
    """20/50/80 分位带与极值。序列为空时各项为 None。"""
    if not series:
        return {"p20": None, "p50": None, "p80": None, "min": None, "max": None}
    s = sorted(series)
    return {
        "p20": round(_quantile(s, 0.20), 4),
        "p50": round(_quantile(s, 0.50), 4),
        "p80": round(_quantile(s, 0.80), 4),
        "min": s[0], "max": s[-1],
    }


def _ttm_eps_by_date(ticker: str) -> list[tuple[str, float]]:
    """(披露日, TTM EPS) 升序列表。用**季度**稀释 EPS 滚动四期求和。

    必须先 quarterly_only 剔除年报条目：EDGAR 把 FY 与 Q1~Q4 混在同一数组，
    年报的 end 还与 Q4 相同。不过滤就会把年度值算进滚动窗口，TTM EPS 虚高数倍，
    PE 被压到真实值的四成左右且不报错。
    """
    rows = concept(ticker, "EarningsPerShareDiluted", "USD/shares", limit=80)
    rows = quarterly_only(rows)
    # concept 返回按报告期降序，这里改升序便于滚动累加
    rows = sorted((r for r in rows if r.get("filed")), key=lambda r: r["end"])
    out: list[tuple[str, float]] = []
    for i in range(3, len(rows)):
        window = rows[i - 3: i + 1]
        ttm = sum(r["val"] for r in window)
        if ttm > 0:
            out.append((rows[i]["filed"], ttm))
    out.sort(key=lambda x: x[0])
    return out


def pe_percentile(ticker: str, years: int = 5) -> dict:
    """当前 PE-TTM 在近 N 年分布中的位置。数据不足时 percentile 为 None。"""
    rng = _RANGE_BY_YEARS.get(years, "5y")
    bars = kline(ticker, "1d", rng)
    eps_points = _ttm_eps_by_date(ticker)
    empty = {"current_pe": None, "percentile": None, "p20": None,
             "p50": None, "p80": None, "samples": 0}
    if not bars or not eps_points:
        return empty

    pes: list[float] = []
    idx = 0
    current_eps = None
    for bar in bars:                    # bars 已按日期升序
        # 向前填充：推进到不晚于当前 K 线日期的最后一个披露点
        while idx < len(eps_points) and eps_points[idx][0] <= bar["date"]:
            current_eps = eps_points[idx][1]
            idx += 1
        if current_eps and current_eps > 0:
            pes.append(bar["close"] / current_eps)

    if not pes:
        return empty
    band = bands(pes)
    current = pes[-1]
    return {
        "current_pe": round(current, 2),
        "percentile": percentile_of(pes, current),
        "p20": band["p20"], "p50": band["p50"], "p80": band["p80"],
        "samples": len(pes),
    }
