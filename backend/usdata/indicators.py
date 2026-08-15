"""技术指标纯计算 —— 无网络、无第三方依赖，全部标准库。

约定：
- 所有函数返回与输入等长的列表，样本不足的位置填 None（不截断，方便与日期数组对齐）。
- EMA 以首值为种子（而非前 n 项 SMA），与主流看盘软件一致。
- MACD 柱状图用西方口径 hist = DIF - DEA（国内软件常画 2×(DIF-DEA)，仅缩放不同）。
- KDJ 在 high==low（无波动）时 RSV 无定义，约定取 50，避免除零。
"""

from __future__ import annotations

import math


def sma(values: list[float], n: int) -> list[float | None]:
    """简单移动平均。前 n-1 位样本不足，填 None。"""
    out: list[float | None] = []
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= n:
            running -= values[i - n]
        out.append(running / n if i >= n - 1 else None)
    return out


def ema(values: list[float], n: int) -> list[float | None]:
    """指数移动平均，alpha = 2/(n+1)，以首值为种子。"""
    if not values:
        return []
    alpha = 2.0 / (n + 1)
    out: list[float | None] = [values[0]]
    prev = values[0]
    for v in values[1:]:
        prev = alpha * v + (1 - alpha) * prev
        out.append(prev)
    return out


def macd(closes: list[float], fast: int = 12, slow: int = 26,
         signal: int = 9) -> dict[str, list[float | None]]:
    """MACD：DIF = EMA(fast) - EMA(slow)；DEA = EMA(DIF, signal)；hist = DIF - DEA。"""
    if not closes:
        return {"dif": [], "dea": [], "hist": []}
    ef = ema(closes, fast)
    es = ema(closes, slow)
    dif = [f - s for f, s in zip(ef, es)]
    dea = ema(dif, signal)
    hist = [d - a for d, a in zip(dif, dea)]
    return {"dif": dif, "dea": dea, "hist": hist}


def rsi(closes: list[float], n: int = 14) -> list[float | None]:
    """Wilder RSI。需要 n 个差分才有第一个值，故前 n 位为 None。"""
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains = losses = 0.0
    for i in range(1, n + 1):
        delta = closes[i] - closes[i - 1]
        gains += max(delta, 0.0)
        losses += max(-delta, 0.0)
    avg_gain, avg_loss = gains / n, losses / n
    out[n] = _rsi_from(avg_gain, avg_loss)
    for i in range(n + 1, len(closes)):
        delta = closes[i] - closes[i - 1]
        # Wilder 平滑：新值权重 1/n，旧均值权重 (n-1)/n
        avg_gain = (avg_gain * (n - 1) + max(delta, 0.0)) / n
        avg_loss = (avg_loss * (n - 1) + max(-delta, 0.0)) / n
        out[i] = _rsi_from(avg_gain, avg_loss)
    return out


def _rsi_from(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0   # 无涨无跌视为中性
    if avg_gain == 0:
        return 0.0
    return 100.0 - 100.0 / (1 + avg_gain / avg_loss)


def kdj(highs: list[float], lows: list[float], closes: list[float],
        n: int = 9) -> dict[str, list[float | None]]:
    """KDJ：RSV=(C-Ln)/(Hn-Ln)*100；K=2/3·K'+1/3·RSV；D=2/3·D'+1/3·K；J=3K-2D。种子 K=D=50。"""
    size = len(closes)
    k_out: list[float | None] = [None] * size
    d_out: list[float | None] = [None] * size
    j_out: list[float | None] = [None] * size
    k = d = 50.0
    for i in range(size):
        if i < n - 1:
            continue
        hi = max(highs[i - n + 1: i + 1])
        lo = min(lows[i - n + 1: i + 1])
        rsv = 50.0 if hi == lo else (closes[i] - lo) / (hi - lo) * 100.0
        k = (2 / 3) * k + (1 / 3) * rsv
        d = (2 / 3) * d + (1 / 3) * k
        k_out[i], d_out[i], j_out[i] = k, d, 3 * k - 2 * d
    return {"k": k_out, "d": d_out, "j": j_out}


def boll(closes: list[float], n: int = 20,
         k: float = 2.0) -> dict[str, list[float | None]]:
    """布林带：中轨 = SMA(n)，上下轨 = 中轨 ± k×总体标准差。"""
    mid = sma(closes, n)
    upper: list[float | None] = []
    lower: list[float | None] = []
    for i, m in enumerate(mid):
        if m is None:
            upper.append(None)
            lower.append(None)
            continue
        window = closes[i - n + 1: i + 1]
        var = sum((x - m) ** 2 for x in window) / n
        sd = math.sqrt(var)
        upper.append(m + k * sd)
        lower.append(m - k * sd)
    return {"mid": mid, "upper": upper, "lower": lower}
