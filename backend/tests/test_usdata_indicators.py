"""技术指标纯计算单测（无网络、确定性、可手算验证）。"""
import pytest

from usdata import indicators as ind


def test_sma_basic():
    # 前 n-1 个位置无足够样本 → None
    assert ind.sma([1, 2, 3, 4, 5], 3) == [None, None, 2.0, 3.0, 4.0]


def test_sma_window_larger_than_data():
    assert ind.sma([1, 2], 5) == [None, None]


def test_ema_seeded_with_first_value():
    # alpha = 2/(2+1) = 2/3，种子取首值
    # e0=1；e1=2/3*2+1/3*1=1.6667；e2=2/3*3+1/3*1.6667=2.5556
    out = ind.ema([1, 2, 3], 2)
    assert out[0] == pytest.approx(1.0)
    assert out[1] == pytest.approx(1.66667, abs=1e-4)
    assert out[2] == pytest.approx(2.55556, abs=1e-4)


def test_rsi_all_gains_is_100():
    # 单调上涨：平均跌幅为 0 → RSI 封顶 100
    closes = list(range(1, 21))
    out = ind.rsi(closes, 14)
    assert out[-1] == pytest.approx(100.0)


def test_rsi_all_losses_is_0():
    closes = list(range(20, 0, -1))
    out = ind.rsi(closes, 14)
    assert out[-1] == pytest.approx(0.0)


def test_rsi_warmup_is_none():
    closes = list(range(1, 21))
    out = ind.rsi(closes, 14)
    assert out[13] is None      # 第 14 个收盘价才产生第一个 RSI（需 14 个差分）
    assert out[14] is not None


def test_boll_constant_series_has_zero_width():
    out = ind.boll([10.0] * 25, 20, 2.0)
    assert out["mid"][-1] == pytest.approx(10.0)
    assert out["upper"][-1] == pytest.approx(10.0)
    assert out["lower"][-1] == pytest.approx(10.0)


def test_kdj_flat_series_stays_at_50():
    # high==low 时 RSV 无定义，约定取 50；K/D 种子也是 50 → 全程 50
    n = 12
    out = ind.kdj([5.0] * n, [5.0] * n, [5.0] * n, 9)
    assert out["k"][-1] == pytest.approx(50.0)
    assert out["d"][-1] == pytest.approx(50.0)
    assert out["j"][-1] == pytest.approx(50.0)


def test_macd_shape_matches_input():
    closes = [float(i) for i in range(1, 60)]
    out = ind.macd(closes)
    assert len(out["dif"]) == len(closes)
    assert len(out["dea"]) == len(closes)
    assert len(out["hist"]) == len(closes)


def test_macd_rising_series_has_positive_dif():
    # 持续上涨中，快线 EMA12 高于慢线 EMA26 → DIF > 0
    closes = [float(i) for i in range(1, 100)]
    out = ind.macd(closes)
    assert out["dif"][-1] > 0
