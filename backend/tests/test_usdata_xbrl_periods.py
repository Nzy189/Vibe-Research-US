"""XBRL 期间口径与标签迁移的回归测试。

两个 bug 都会静默产出错误分析，而不是报错，故必须有测试盯住：
1. EarningsPerShareDiluted 同时含年报(FY)与季报条目，滚动 TTM 时若把年报算进去，
   EPS 会虚高数倍、PE 被压低数倍。
2. 公司会更换 XBRL 标签（Apple 2018 年后 Revenues → RevenueFromContract...），
   只取「第一个非空标签」会永远停在废弃标签的陈旧数据上。
"""
import pytest

from usdata import sec


def _mixed_eps():
    """同一份 companyconcept 里季报与年报并存 —— 真实 EDGAR 就长这样。"""
    return {"units": {"USD/shares": [
        # 四个季度（每期约 90 天）
        {"start": "2023-10-01", "end": "2023-12-30", "val": 2.18,
         "fy": 2024, "fp": "Q1", "form": "10-Q", "filed": "2024-02-02"},
        {"start": "2023-12-31", "end": "2024-03-30", "val": 1.53,
         "fy": 2024, "fp": "Q2", "form": "10-Q", "filed": "2024-05-03"},
        {"start": "2024-03-31", "end": "2024-06-29", "val": 1.40,
         "fy": 2024, "fp": "Q3", "form": "10-Q", "filed": "2024-08-02"},
        {"start": "2024-06-30", "end": "2024-09-28", "val": 0.97,
         "fy": 2024, "fp": "Q4", "form": "10-K", "filed": "2024-11-01"},
        # 年报：跨度 ~365 天，end 与 Q4 相同 —— 混进去就会让 TTM 翻倍
        {"start": "2023-10-01", "end": "2024-09-28", "val": 6.08,
         "fy": 2024, "fp": "FY", "form": "10-K", "filed": "2024-11-01"},
    ]}}


def test_parse_concept_keeps_start_for_period_length():
    """必须保留 start，否则无法区分季报与年报。"""
    rows = sec.parse_concept(_mixed_eps(), "USD/shares", 20)
    assert all("start" in r for r in rows)


def test_quarterly_only_drops_annual_rows():
    rows = sec.parse_concept(_mixed_eps(), "USD/shares", 20)
    q = sec.quarterly_only(rows)
    assert len(q) == 4, "应只剩四个季度，年报那条必须被剔除"
    assert all(r["fp"] != "FY" for r in q)
    # 四季合计 = 真实 TTM EPS，与年报披露值一致
    assert sum(r["val"] for r in q) == pytest.approx(6.08, abs=0.01)


def test_quarterly_only_keeps_rows_without_start():
    """缺 start 的条目无法判断期间长度，保守保留而不是丢弃。"""
    rows = [{"end": "2024-09-28", "val": 1.0, "fp": "Q4", "filed": "2024-11-01"}]
    assert len(sec.quarterly_only(rows)) == 1


def test_merge_series_prefers_newest_across_tag_migration():
    """标签迁移：旧标签停在 2018，新标签从 2019 起。合并后应以新数据打头。"""
    old = [{"end": "2018-09-29", "val": 265_595_000_000, "fp": "FY",
            "start": "2017-10-01", "filed": "2018-11-05"}]
    new = [{"end": "2024-09-28", "val": 391_035_000_000, "fp": "FY",
            "start": "2023-10-01", "filed": "2024-11-01"},
           {"end": "2023-09-30", "val": 383_285_000_000, "fp": "FY",
            "start": "2022-10-02", "filed": "2023-11-03"}]
    merged = sec.merge_series([old, new], limit=8)
    assert merged[0]["end"] == "2024-09-28"
    assert len(merged) == 3          # 三期都保留，不是只取一个标签


def test_merge_series_dedupes_overlapping_periods():
    a = [{"end": "2024-09-28", "val": 100, "fp": "FY", "filed": "2024-11-01"}]
    b = [{"end": "2024-09-28", "val": 100, "fp": "FY", "filed": "2025-02-01"}]
    assert len(sec.merge_series([a, b], limit=8)) == 1


@pytest.mark.live
def test_financial_trend_returns_recent_revenue():
    """回归 Bug 2：营收必须是近几年的，不能停在 2018。"""
    out = sec.financial_trend("AAPL", 4)
    assert out["revenue"], "营收序列不应为空"
    assert out["revenue"][0]["end"] > "2023-01-01", (
        f"营收最新一期是 {out['revenue'][0]['end']}，疑似卡在废弃标签上")


@pytest.mark.live
def test_financial_trend_revenue_is_single_quarter_not_ytd():
    """回归 Bug 3：10-Q 报的是财年累计数，混进来会让营收看上去逐季暴涨。

    单季营收应在同一量级波动，而不是单调累加。用「最大值 < 最小值×2.5」把
    累计序列（143.8→254.9→364.4，比值 2.5+）挡在外面。
    """
    out = sec.financial_trend("AAPL", 4)
    vals = [r["val"] for r in out["revenue"]]
    assert len(vals) >= 3
    assert max(vals) < min(vals) * 2.5, (
        f"营收序列疑似财年累计而非单季：{[round(v/1e9,1) for v in vals]}")


@pytest.mark.live
def test_financial_trend_keeps_balance_sheet_items():
    """存量指标（资产）是时点值、无 start，不能被季度过滤误杀。"""
    out = sec.financial_trend("AAPL", 4)
    assert out["assets"], "资产序列不应为空"
    assert out["assets"][0]["val"] > 0


@pytest.mark.live
def test_pe_percentile_matches_reported_pe():
    """回归 Bug 1：自算 PE 应与 Yahoo 报告的 PE(TTM) 同量级（±35%）。"""
    from usdata import fundamentals as fd
    from usdata import percentile as pc

    reported = fd.valuation("AAPL")["pe_ttm"]
    computed = pc.pe_percentile("AAPL", 5)["current_pe"]
    assert reported and computed
    ratio = computed / reported
    assert 0.65 < ratio < 1.35, (
        f"自算 PE {computed} 与报告 PE {reported} 相差过大（比值 {ratio:.2f}）")
