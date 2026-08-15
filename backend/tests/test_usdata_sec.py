"""SEC 申报解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import sec


def _submissions():
    return {
        "cik": "320193", "name": "Apple Inc.",
        "filings": {"recent": {
            "form": ["10-K", "8-K", "10-Q", "4"],
            "filingDate": ["2024-11-01", "2024-10-31", "2024-08-02", "2024-08-01"],
            "accessionNumber": ["0000320193-24-000123", "0000320193-24-000122",
                                "0000320193-24-000081", "0000320193-24-000080"],
            "primaryDocument": ["aapl-20240928.htm", "aapl-20241031.htm",
                                "aapl-20240629.htm", "xslF345X05/wk-form4.html"],
            "primaryDocDescription": ["10-K", "8-K", "10-Q", "FORM 4"],
        }},
    }


def test_parse_filings_returns_all_when_no_filter():
    rows = sec.parse_filings(_submissions(), None, 20)
    assert len(rows) == 4
    assert rows[0]["form"] == "10-K"
    assert rows[0]["filed"] == "2024-11-01"


def test_parse_filings_filters_by_form():
    rows = sec.parse_filings(_submissions(), ["10-K", "10-Q"], 20)
    assert [r["form"] for r in rows] == ["10-K", "10-Q"]


def test_parse_filings_respects_limit():
    rows = sec.parse_filings(_submissions(), None, 2)
    assert len(rows) == 2


def test_parse_filings_builds_archive_url():
    rows = sec.parse_filings(_submissions(), ["10-K"], 1)
    # accession 去掉横线作路径段，CIK 去前导零
    assert rows[0]["url"] == (
        "https://www.sec.gov/Archives/edgar/data/320193/"
        "000032019324000123/aapl-20240928.htm"
    )


def test_parse_filings_empty():
    assert sec.parse_filings({}, None, 10) == []
    assert sec.parse_filings({"filings": {"recent": {}}}, None, 10) == []


@pytest.mark.live
def test_cik_for_live():
    assert sec.cik_for("AAPL") == "0000320193"
    assert sec.cik_for("NOT_A_REAL_TICKER_XYZ") is None


@pytest.mark.live
def test_filings_live():
    rows = sec.filings("AAPL", ["10-K"], 3)
    assert len(rows) >= 1
    assert all(r["form"] == "10-K" for r in rows)
    assert rows[0]["url"].startswith("https://www.sec.gov/Archives/")
