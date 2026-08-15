"""宏观数据解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import macro


_CSV = (
    "Date,1 Mo,3 Mo,6 Mo,1 Yr,2 Yr,5 Yr,10 Yr,30 Yr\n"
    "08/14/2026,4.32,4.28,4.15,3.95,3.72,3.85,4.21,4.55\n"
    "08/13/2026,4.31,4.27,4.14,3.94,3.70,3.83,4.19,4.53\n"
)


def test_parse_yield_curve_maps_tenors():
    rows = macro.parse_yield_curve(_CSV)
    assert rows[0]["date"] == "2026-08-14"
    assert rows[0]["10y"] == pytest.approx(4.21)
    assert rows[0]["1mo"] == pytest.approx(4.32)
    assert rows[0]["30y"] == pytest.approx(4.55)


def test_parse_yield_curve_sorted_desc():
    rows = macro.parse_yield_curve(_CSV)
    assert rows[0]["date"] > rows[1]["date"]


def test_parse_yield_curve_respects_limit():
    assert len(macro.parse_yield_curve(_CSV, limit=1)) == 1


def test_parse_yield_curve_tolerates_blank_cells():
    """财政部对某些期限某些日子会留空，必须给 None 而不是崩。"""
    csv = ("Date,1 Mo,10 Yr\n"
           "08/14/2026,,4.21\n")
    rows = macro.parse_yield_curve(csv)
    assert rows[0]["1mo"] is None
    assert rows[0]["10y"] == pytest.approx(4.21)


def test_parse_yield_curve_empty():
    assert macro.parse_yield_curve("") == []


@pytest.mark.live
def test_yield_curve_live():
    rows = macro.yield_curve(limit=5)
    assert len(rows) >= 1
    assert rows[0]["10y"] is not None


@pytest.mark.live
def test_cot_live():
    rows = macro.cot(limit=5)
    assert len(rows) >= 1
