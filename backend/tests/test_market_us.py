"""美股市场层单测。缓存与派生计算离线可测；取数走 live。"""
import pytest

import market


def setup_function():
    market._CACHE.clear()


def test_cached_stores_and_reuses():
    calls = []

    def fn():
        calls.append(1)
        return [{"x": 1}]

    assert market._cached("k", fn) == [{"x": 1}]
    assert market._cached("k", fn) == [{"x": 1}]
    assert len(calls) == 1, "第二次应命中缓存"


def test_cached_does_not_store_empty():
    """数据源故障返回空时不能缓存，否则 5 分钟内一直空。"""
    calls = []

    def fn():
        calls.append(1)
        return []

    market._cached("k", fn)
    market._cached("k", fn)
    assert len(calls) == 2


def test_sector_etf_list_covers_11_gics_sectors():
    assert len(market._SECTOR_ETFS) == 11
    symbols = {s["symbol"] for s in market._SECTOR_ETFS}
    assert {"XLK", "XLF", "XLE", "XLV", "XLY"} <= symbols


def test_breadth_from_sectors_counts_up_down():
    rows = [{"change_pct": 1.2}, {"change_pct": -0.4}, {"change_pct": 0.0},
            {"change_pct": None}, {"change_pct": 2.5}]
    out = market._breadth_from(rows)
    assert out["up"] == 2
    assert out["down"] == 1
    assert out["flat"] == 1
    assert out["total"] == 4          # change_pct 为 None 的不计入


def test_breadth_from_empty():
    out = market._breadth_from([])
    assert out["total"] == 0
    assert out["up"] == 0


@pytest.mark.live
def test_get_indices_live():
    rows = market.get_indices()
    assert {"spx", "ndx", "dji"} <= {r["key"] for r in rows}


@pytest.mark.live
def test_get_sector_etfs_live():
    rows = market.get_sector_etfs()
    assert len(rows) >= 9
    assert all("name" in r and "symbol" in r for r in rows)


@pytest.mark.live
def test_get_overview_live():
    out = market.get_overview()
    assert out["indices"]
    assert out["sectors"]
    assert "breadth" in out
