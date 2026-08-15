"""估值分位纯计算单测（离线）+ 联网冒烟。"""
import pytest

from usdata import percentile as pc


def test_percentile_of_midpoint():
    assert pc.percentile_of([1, 2, 3, 4, 5], 3) == pytest.approx(40.0)


def test_percentile_of_minimum_is_zero():
    assert pc.percentile_of([10, 20, 30], 10) == pytest.approx(0.0)


def test_percentile_of_above_all_is_100():
    assert pc.percentile_of([10, 20, 30], 99) == pytest.approx(100.0)


def test_percentile_of_empty_series():
    assert pc.percentile_of([], 5) is None


def test_bands_quantiles():
    out = pc.bands(list(range(1, 101)))     # 1..100
    assert out["p20"] == pytest.approx(20.8, abs=0.5)
    assert out["p50"] == pytest.approx(50.5, abs=0.5)
    assert out["p80"] == pytest.approx(80.2, abs=0.5)
    assert out["min"] == 1
    assert out["max"] == 100


def test_bands_empty():
    out = pc.bands([])
    assert out["p50"] is None


@pytest.mark.live
def test_pe_percentile_live():
    out = pc.pe_percentile("AAPL", 5)
    assert out["current_pe"] > 0
    assert 0 <= out["percentile"] <= 100
    assert out["samples"] > 200          # 五年日线应有上千个样本
