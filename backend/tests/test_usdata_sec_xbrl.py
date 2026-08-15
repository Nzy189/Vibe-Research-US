"""XBRL 解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import sec


def _concept():
    return {
        "tag": "Revenues", "units": {"USD": [
            {"end": "2023-09-30", "val": 383285000000, "fy": 2023, "fp": "FY",
             "form": "10-K", "filed": "2023-11-03", "frame": "CY2023"},
            {"end": "2024-09-28", "val": 391035000000, "fy": 2024, "fp": "FY",
             "form": "10-K", "filed": "2024-11-01", "frame": "CY2024"},
            # 同一期会被多份申报重复报告，10-K 与后续 10-Q 都带这条
            {"end": "2024-09-28", "val": 391035000000, "fy": 2024, "fp": "FY",
             "form": "10-Q", "filed": "2025-02-01"},
        ]}
    }


def test_parse_concept_sorts_desc_by_end():
    rows = sec.parse_concept(_concept())
    assert rows[0]["end"] == "2024-09-28"
    assert rows[-1]["end"] == "2023-09-30"


def test_parse_concept_dedupes_same_period():
    """同一报告期被多份申报重复报告，只保留一条，否则趋势图会出现重复点。"""
    rows = sec.parse_concept(_concept())
    ends = [r["end"] for r in rows]
    assert len(ends) == len(set(ends))


def test_parse_concept_respects_limit():
    assert len(sec.parse_concept(_concept(), limit=1)) == 1


def test_parse_concept_missing_unit():
    assert sec.parse_concept(_concept(), unit="EUR") == []
    assert sec.parse_concept({}) == []


def _fts():
    return {"hits": {"total": {"value": 2}, "hits": [
        {"_id": "0000320193-24-000123:aapl-20240928.htm",
         "_source": {"root_forms": ["10-K"], "file_date": "2024-11-01",
                     "display_names": ["Apple Inc.  (AAPL)"], "ciks": ["0000320193"]}},
        {"_id": "0001018724-24-000008:amzn-20231231.htm",
         "_source": {"root_forms": ["10-K"], "file_date": "2024-02-02",
                     "display_names": ["AMAZON COM INC  (AMZN)"], "ciks": ["0001018724"]}},
    ]}}


def test_parse_fulltext_splits_id_into_accession_and_doc():
    rows = sec.parse_fulltext(_fts(), 20)
    assert rows[0]["accession"] == "0000320193-24-000123"
    assert rows[0]["doc"] == "aapl-20240928.htm"
    assert rows[0]["form"] == "10-K"
    assert rows[0]["company"] == "Apple Inc.  (AAPL)"
    assert rows[0]["cik"] == "0000320193"


def test_parse_fulltext_respects_limit():
    assert len(sec.parse_fulltext(_fts(), 1)) == 1


def test_parse_fulltext_empty():
    assert sec.parse_fulltext({}, 10) == []
    assert sec.parse_fulltext({"hits": {"hits": []}}, 10) == []


@pytest.mark.live
def test_concept_live():
    rows = sec.concept("AAPL", "EarningsPerShareDiluted", "USD/shares", 4)
    assert len(rows) >= 1
    assert rows[0]["val"] > 0


@pytest.mark.live
def test_financial_trend_live():
    out = sec.financial_trend("AAPL", 4)
    assert out["revenue"], "营收序列不应为空"
    assert out["revenue"][0]["val"] > 0


@pytest.mark.live
def test_fulltext_search_live():
    rows = sec.fulltext_search("climate risk", ["10-K"], 5)
    assert len(rows) >= 1
    assert all(r["accession"] for r in rows)
