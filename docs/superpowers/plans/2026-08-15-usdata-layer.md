# usdata 美股数据层 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立 `backend/usdata/` 美股数据层，覆盖报价、K线、技术指标、基本面、SEC EDGAR、宏观六个能力，全部带测试。

**Architecture:** 七个单一职责模块。`http.py` 承担所有网络关切（限速、重试、鉴权头、cookie-crumb），其余模块只做「取数 + 解析 + 裁剪」，不各自处理 HTTP 细节。纯计算的 `indicators.py` 完全不碰网络，可离线全覆盖测试。

**Tech Stack:** Python 3.10+，仅依赖 `requests`（已在 requirements.txt）。指标计算用纯标准库，不引入 pandas/numpy。测试用 pytest，沿用 backend/conftest.py 已注册的 `live` 标记。

## Global Constraints

- SEC 请求限速：官方硬限 10 req/s，本项目全局令牌桶压到 **8 req/s**
- SEC User-Agent 必须携带真实联系方式，格式 `<Name> <email>`；缺失或格式不符时**导入即抛 `MissingContact`**，不允许运行到请求时才 403
- 联系方式从环境变量 `SEC_CONTACT` 读取，写在 `backend/.env`（已被 .gitignore 忽略），**绝不写入任何提交到版本库的文件**
- 所有时间内部统一 UTC 存储；模块不做本地化，展示层负责时区转换
- 网络测试一律加 `@pytest.mark.live` 标记，默认 `-m "not live"` 跳过
- 所有工作在分支 `us-first` 上进行
- 测试命令一律在 `backend/` 目录下执行：`.venv/Scripts/pytest`（Windows）

---

### Task 1: 技术指标纯计算模块

**Files:**
- Create: `backend/usdata/__init__.py`
- Create: `backend/usdata/indicators.py`
- Test: `backend/tests/test_usdata_indicators.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - `sma(values: list[float], n: int) -> list[float | None]`
  - `ema(values: list[float], n: int) -> list[float | None]`
  - `macd(closes: list[float], fast=12, slow=26, signal=9) -> dict` → `{"dif": [...], "dea": [...], "hist": [...]}`
  - `rsi(closes: list[float], n: int = 14) -> list[float | None]`
  - `kdj(highs, lows, closes, n=9) -> dict` → `{"k": [...], "d": [...], "j": [...]}`
  - `boll(closes: list[float], n=20, k=2.0) -> dict` → `{"mid": [...], "upper": [...], "lower": [...]}`

- [ ] **Step 1: 建包并写失败测试**

创建 `backend/usdata/__init__.py`（空文件），然后写 `backend/tests/test_usdata_indicators.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_indicators.py -v`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.indicators'`

- [ ] **Step 3: 实现 indicators.py**

创建 `backend/usdata/indicators.py`：

```python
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
```

- [ ] **Step 4: 跑测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_indicators.py -v`
Expected: 10 passed

- [ ] **Step 5: 提交**

```bash
git add backend/usdata/__init__.py backend/usdata/indicators.py backend/tests/test_usdata_indicators.py
git commit -m "feat(usdata): 技术指标纯计算模块 MA/EMA/MACD/RSI/KDJ/BOLL"
```

---

### Task 2: HTTP 基础设施（限速 / SEC 鉴权 / Yahoo crumb）

**Files:**
- Create: `backend/usdata/http.py`
- Create: `backend/.env.example`（若已存在则修改，追加 SEC_CONTACT 段）
- Test: `backend/tests/test_usdata_http.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - `class MissingContact(RuntimeError)`
  - `class RateLimiter` —— `RateLimiter(rate_per_sec: float, now=time.monotonic, sleep=time.sleep)`，方法 `acquire() -> None`
  - `sec_user_agent() -> str` —— 校验并返回 SEC User-Agent，不合格抛 `MissingContact`
  - `sec_get(url: str, params: dict | None = None, timeout: int = 15) -> requests.Response`
  - `yahoo_get(url: str, params: dict | None = None, timeout: int = 15) -> requests.Response`
  - `plain_get(url: str, params: dict | None = None, headers: dict | None = None, timeout: int = 15) -> requests.Response`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_http.py`：

```python
"""HTTP 基础设施单测。限速与鉴权校验全部离线可测（注入假时钟）。"""
import pytest

from usdata import http as uh


def test_rate_limiter_spaces_calls_with_fake_clock():
    """8 req/s → 相邻两次 acquire 至少间隔 0.125s。用假时钟验证，不真的 sleep。"""
    clock = [0.0]
    slept: list[float] = []

    def fake_now():
        return clock[0]

    def fake_sleep(sec):
        slept.append(sec)
        clock[0] += sec

    rl = uh.RateLimiter(8.0, now=fake_now, sleep=fake_sleep)
    rl.acquire()          # 首次不等待
    rl.acquire()          # 第二次需补足 0.125s
    assert slept == pytest.approx([0.125], abs=1e-6)


def test_rate_limiter_no_sleep_when_enough_time_passed():
    clock = [0.0]
    slept: list[float] = []
    rl = uh.RateLimiter(8.0, now=lambda: clock[0],
                        sleep=lambda s: slept.append(s))
    rl.acquire()
    clock[0] = 10.0       # 已过去远超间隔
    rl.acquire()
    assert slept == []


def test_sec_user_agent_requires_env(monkeypatch):
    monkeypatch.delenv("SEC_CONTACT", raising=False)
    with pytest.raises(uh.MissingContact):
        uh.sec_user_agent()


def test_sec_user_agent_rejects_missing_email(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "Some Name")
    with pytest.raises(uh.MissingContact):
        uh.sec_user_agent()


def test_sec_user_agent_accepts_name_and_email(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "Jane Doe jane@example.com")
    assert uh.sec_user_agent() == "Jane Doe jane@example.com"


def test_sec_user_agent_strips_whitespace(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "  Jane Doe jane@example.com  ")
    assert uh.sec_user_agent() == "Jane Doe jane@example.com"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_http.py -v`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.http'`

- [ ] **Step 3: 实现 http.py**

创建 `backend/usdata/http.py`：

```python
"""统一 HTTP 层 —— 限速、重试、鉴权头、Yahoo cookie-crumb。

三个出口，按数据源的鉴权要求区分：
- sec_get()   SEC EDGAR：强制 User-Agent 带真实联系方式，全局 8 req/s 令牌桶
- yahoo_get() Yahoo：需先取 cookie 再换 crumb，进程内缓存、失效自动重取
- plain_get() 其余无鉴权源（Treasury / CFTC / Nasdaq）

设计取舍：限速器注入 now/sleep 而不是直接调 time，是为了让间隔逻辑能用假时钟离线测，
否则这块只能靠真等待验证，测试要么慢要么不确定。
"""

from __future__ import annotations

import os
import re
import threading
import time

import requests

_BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
               "AppleWebKit/537.36")

# SEC 官方硬限 10 req/s。压到 8 留安全边际——踩线会被封 IP，且封禁是按小时计的。
_SEC_RATE = 8.0

# 形如 "Jane Doe jane@example.com"：要求至少一个空格分隔的姓名 + 一个邮箱
_CONTACT_RE = re.compile(r"^\S.*\s+[^@\s]+@[^@\s]+\.[^@\s]+$")


class MissingContact(RuntimeError):
    """SEC_CONTACT 未配置或格式不符。

    SEC 明确要求 User-Agent 携带可联系到人的姓名与邮箱，否则返回 403。
    在入口处直接抛，而不是等到请求时才 403 —— 后者的报错信息会淹没在网络异常里，
    排查成本高得多。
    """


class RateLimiter:
    """令牌桶限速：保证相邻两次 acquire 间隔不小于 1/rate 秒。线程安全。"""

    def __init__(self, rate_per_sec: float, now=time.monotonic, sleep=time.sleep):
        self._interval = 1.0 / rate_per_sec
        self._now = now
        self._sleep = sleep
        self._last = None
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            if self._last is not None:
                wait = self._interval - (self._now() - self._last)
                if wait > 0:
                    self._sleep(wait)
            self._last = self._now()


_sec_limiter = RateLimiter(_SEC_RATE)
_sec_session = requests.Session()


def sec_user_agent() -> str:
    """读取并校验 SEC_CONTACT。格式：'<姓名> <邮箱>'。"""
    raw = (os.environ.get("SEC_CONTACT") or "").strip()
    if not raw:
        raise MissingContact(
            "未配置 SEC_CONTACT。SEC EDGAR 要求 User-Agent 携带真实姓名与邮箱，"
            "否则一律 403。请在 backend/.env 写入：SEC_CONTACT=你的姓名 你的邮箱"
        )
    if not _CONTACT_RE.match(raw):
        raise MissingContact(
            f"SEC_CONTACT 格式不符：{raw!r}。需要 '<姓名> <邮箱>'，"
            "例如 'Jane Doe jane@example.com'"
        )
    return raw


def sec_get(url: str, params: dict | None = None, timeout: int = 15):
    """SEC EDGAR 请求：强制联系方式 + 全局限速。"""
    _sec_limiter.acquire()
    return _sec_session.get(
        url, params=params, timeout=timeout,
        headers={"User-Agent": sec_user_agent(),
                 "Accept-Encoding": "gzip, deflate"},
    )


_yahoo_lock = threading.Lock()
_yahoo_state: dict = {"session": None, "crumb": None}


def _new_yahoo_session() -> tuple[requests.Session, str]:
    s = requests.Session()
    s.headers["User-Agent"] = _BROWSER_UA
    s.get("https://fc.yahoo.com", timeout=10)          # 只为拿 cookie，状态码不重要
    r = s.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=10)
    r.raise_for_status()
    return s, r.text.strip()


def yahoo_get(url: str, params: dict | None = None, timeout: int = 15):
    """Yahoo 请求：自动附带 crumb；401/403 时重建会话重试一次。"""
    with _yahoo_lock:
        if _yahoo_state["session"] is None:
            _yahoo_state["session"], _yahoo_state["crumb"] = _new_yahoo_session()
        session, crumb = _yahoo_state["session"], _yahoo_state["crumb"]

    q = dict(params or {})
    q["crumb"] = crumb
    r = session.get(url, params=q, timeout=timeout)
    if r.status_code in (401, 403):
        # crumb 会过期。重建一次；仍失败就把响应交给调用方处理，不无限重试。
        with _yahoo_lock:
            _yahoo_state["session"], _yahoo_state["crumb"] = _new_yahoo_session()
            session, crumb = _yahoo_state["session"], _yahoo_state["crumb"]
        q["crumb"] = crumb
        r = session.get(url, params=q, timeout=timeout)
    return r


def plain_get(url: str, params: dict | None = None,
              headers: dict | None = None, timeout: int = 15):
    """无鉴权源（Treasury / CFTC / Nasdaq）。Nasdaq 会挑 UA，统一带浏览器 UA。"""
    h = {"User-Agent": _BROWSER_UA}
    if headers:
        h.update(headers)
    return requests.get(url, params=params, headers=h, timeout=timeout)
```

- [ ] **Step 4: 跑测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_http.py -v`
Expected: 6 passed

- [ ] **Step 5: 写 .env.example**

创建或追加 `backend/.env.example`（此文件**会**进版本库，故只放占位符，绝不放真实邮箱）：

```bash
# SEC EDGAR 要求 User-Agent 携带真实姓名与邮箱，否则一律 403。
# 复制本文件为 .env 并填入你自己的信息（.env 已被 .gitignore 忽略）。
SEC_CONTACT=Your Name your@email.com
```

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/http.py backend/tests/test_usdata_http.py backend/.env.example
git commit -m "feat(usdata): HTTP 层——SEC 限速与联系方式校验、Yahoo crumb 会话"
```

---

### Task 3: 报价与指数

**Files:**
- Create: `backend/usdata/quote.py`
- Test: `backend/tests/test_usdata_quote.py`

**Interfaces:**
- Consumes: `usdata.http.yahoo_get`, `usdata.http.plain_get`
- Produces:
  - `parse_yahoo_quote(raw: dict) -> dict` —— 纯解析，离线可测。返回键：`code,name,price,open,high,low,prev_close,change_pct,volume,mcap,currency`
  - `quotes(symbols: list[str]) -> dict[str, dict]` —— ticker → 上述结构
  - `indices() -> list[dict]` —— 美股主要指数快照，键：`key,name,price,change_pct`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_quote.py`：

```python
"""报价解析单测（离线）+ 联网冒烟（live）。"""
import pytest

from usdata import quote as q


def _raw(**over):
    base = {
        "symbol": "AAPL", "shortName": "Apple Inc.",
        "regularMarketPrice": 195.5, "regularMarketOpen": 193.0,
        "regularMarketDayHigh": 196.2, "regularMarketDayLow": 192.8,
        "regularMarketPreviousClose": 192.0,
        "regularMarketChangePercent": 1.8229,
        "regularMarketVolume": 51234567,
        "marketCap": 3020000000000, "currency": "USD",
    }
    base.update(over)
    return base


def test_parse_yahoo_quote_maps_fields():
    out = q.parse_yahoo_quote(_raw())
    assert out["code"] == "AAPL"
    assert out["name"] == "Apple Inc."
    assert out["price"] == pytest.approx(195.5)
    assert out["prev_close"] == pytest.approx(192.0)
    assert out["change_pct"] == pytest.approx(1.82, abs=0.01)
    assert out["mcap"] == 3020000000000
    assert out["currency"] == "USD"


def test_parse_yahoo_quote_tolerates_missing_fields():
    """字段缺失必须返回 None 而不是 KeyError —— 盘前盘后有些字段确实不返回。"""
    out = q.parse_yahoo_quote({"symbol": "XYZ"})
    assert out["code"] == "XYZ"
    assert out["price"] is None
    assert out["change_pct"] is None
    assert out["mcap"] is None


def test_parse_yahoo_quote_rejects_non_numeric():
    out = q.parse_yahoo_quote(_raw(regularMarketPrice="N/A"))
    assert out["price"] is None


@pytest.mark.live
def test_quotes_live():
    out = q.quotes(["AAPL", "MSFT"])
    assert set(out) == {"AAPL", "MSFT"}
    assert out["AAPL"]["price"] > 0
    assert out["AAPL"]["currency"] == "USD"


@pytest.mark.live
def test_indices_live():
    out = q.indices()
    keys = {i["key"] for i in out}
    assert {"spx", "ndx", "dji"} <= keys
    assert all(i["price"] is not None for i in out)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_quote.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.quote'`

- [ ] **Step 3: 实现 quote.py**

创建 `backend/usdata/quote.py`：

```python
"""美股报价与指数 —— Yahoo quote 为主源。

解析与取数分离：parse_yahoo_quote 是纯函数，字段映射的正确性能离线测；
网络部分只负责把 raw 拿回来。上游项目把两者揉在一起，导致字段映射错了
（如 #28 的 turnover/changePct 键名根本不存在）只能靠联网测才发现。
"""

from __future__ import annotations

from .http import yahoo_get

_QUOTE_URL = "https://query2.finance.yahoo.com/v7/finance/quote"

# 美股核心指数。^GSPC/^IXIC/^DJI 是 Yahoo 的指数代码；VIX 用于看波动率环境。
_INDICES = (
    {"key": "spx", "name": "标普500", "symbol": "^GSPC"},
    {"key": "ndx", "name": "纳斯达克综合", "symbol": "^IXIC"},
    {"key": "dji", "name": "道琼斯", "symbol": "^DJI"},
    {"key": "rut", "name": "罗素2000", "symbol": "^RUT"},
    {"key": "vix", "name": "VIX 波动率", "symbol": "^VIX"},
)


def _num(v):
    """只接受真数字。Yahoo 偶尔回 'N/A' 或 None，直接转 float 会抛。"""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def parse_yahoo_quote(raw: dict) -> dict:
    """Yahoo quote 单条 → 统一结构。任何字段缺失都返回 None，不抛。"""
    pct = _num(raw.get("regularMarketChangePercent"))
    return {
        "code": raw.get("symbol"),
        "name": raw.get("shortName") or raw.get("longName") or raw.get("symbol"),
        "price": _num(raw.get("regularMarketPrice")),
        "open": _num(raw.get("regularMarketOpen")),
        "high": _num(raw.get("regularMarketDayHigh")),
        "low": _num(raw.get("regularMarketDayLow")),
        "prev_close": _num(raw.get("regularMarketPreviousClose")),
        "change_pct": round(pct, 2) if pct is not None else None,
        "volume": _num(raw.get("regularMarketVolume")),
        "mcap": _num(raw.get("marketCap")),
        "currency": raw.get("currency"),
    }


def quotes(symbols: list[str]) -> dict[str, dict]:
    """批量报价。ticker → 结构；查不到的 ticker 不出现在结果里。"""
    syms = [s.strip().upper() for s in symbols if s and s.strip()]
    if not syms:
        return {}
    r = yahoo_get(_QUOTE_URL, params={"symbols": ",".join(syms)})
    r.raise_for_status()
    rows = ((r.json() or {}).get("quoteResponse") or {}).get("result") or []
    out = {}
    for row in rows:
        if isinstance(row, dict) and row.get("symbol"):
            out[row["symbol"]] = parse_yahoo_quote(row)
    return out


def indices() -> list[dict]:
    """美股主要指数快照。取不到的档跳过，不让单个指数拖垮整块。"""
    got = quotes([i["symbol"] for i in _INDICES])
    out = []
    for idx in _INDICES:
        row = got.get(idx["symbol"])
        if not row:
            continue
        out.append({"key": idx["key"], "name": idx["name"],
                    "price": row["price"], "change_pct": row["change_pct"]})
    return out
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_quote.py -v -m "not live"`
Expected: 3 passed, 2 deselected

- [ ] **Step 5: 跑联网冒烟确认数据源真的通**

Run: `.venv/Scripts/pytest tests/test_usdata_quote.py -v -m live`
Expected: 2 passed

若失败，先确认 Yahoo crumb 流程：`.venv/Scripts/python -c "from usdata.http import yahoo_get; print(yahoo_get('https://query2.finance.yahoo.com/v7/finance/quote', {'symbols':'AAPL'}).status_code)"`，应打印 200。

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/quote.py backend/tests/test_usdata_quote.py
git commit -m "feat(usdata): 美股报价与指数快照"
```

---

### Task 4: 历史 K 线

**Files:**
- Create: `backend/usdata/kline.py`
- Test: `backend/tests/test_usdata_kline.py`

**Interfaces:**
- Consumes: `usdata.http.yahoo_get`
- Produces:
  - `parse_yahoo_chart(raw: dict) -> list[dict]` —— 纯解析。每条键：`date,open,high,low,close,volume`，`date` 为 `YYYY-MM-DD`（UTC）
  - `kline(symbol: str, period: str = "1d", rng: str = "1y") -> list[dict]` —— `period` ∈ `1d/1wk/1mo`，`rng` ∈ `1mo/6mo/1y/5y/10y/max`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_kline.py`：

```python
"""K 线解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import kline as k


def _chart(**over):
    base = {
        "chart": {"result": [{
            "timestamp": [1704153600, 1704240000],   # 2024-01-02, 2024-01-03 UTC
            "indicators": {"quote": [{
                "open": [187.15, 184.22], "high": [188.44, 185.88],
                "low": [183.89, 183.43], "close": [185.64, 184.25],
                "volume": [82488700, 58414500],
            }]},
        }], "error": None}
    }
    base["chart"]["result"][0].update(over)
    return base


def test_parse_yahoo_chart_rows():
    rows = k.parse_yahoo_chart(_chart())
    assert len(rows) == 2
    assert rows[0]["date"] == "2024-01-02"
    assert rows[0]["close"] == pytest.approx(185.64)
    assert rows[1]["volume"] == 58414500


def test_parse_yahoo_chart_skips_null_bars():
    """Yahoo 在停牌/半日市会返回 null 收盘价，这种条目必须丢掉而不是变成 0。"""
    raw = _chart()
    raw["chart"]["result"][0]["indicators"]["quote"][0]["close"] = [185.64, None]
    rows = k.parse_yahoo_chart(raw)
    assert len(rows) == 1
    assert rows[0]["date"] == "2024-01-02"


def test_parse_yahoo_chart_empty_result():
    assert k.parse_yahoo_chart({"chart": {"result": [], "error": None}}) == []
    assert k.parse_yahoo_chart({}) == []


@pytest.mark.live
def test_kline_live():
    rows = k.kline("AAPL", "1d", "1mo")
    assert len(rows) > 10
    assert rows[0]["date"] < rows[-1]["date"]      # 升序
    assert all(r["close"] > 0 for r in rows)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_kline.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.kline'`

- [ ] **Step 3: 实现 kline.py**

创建 `backend/usdata/kline.py`：

```python
"""历史 K 线 —— Yahoo chart（美股可回溯到 1984）。

时间戳一律按 UTC 转日期字符串。不做本地时区转换：本项目的数据层统一存 UTC，
时区是展示层的事，在这里转会导致同一根 K 线在不同机器上落到不同日期。
"""

from __future__ import annotations

from datetime import datetime, timezone

from .http import yahoo_get

_CHART_URL = "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}"

_PERIODS = ("1d", "1wk", "1mo")
_RANGES = ("1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max")


def parse_yahoo_chart(raw: dict) -> list[dict]:
    """Yahoo chart 响应 → 升序 K 线列表。收盘价为 null 的条目丢弃。"""
    result = ((raw or {}).get("chart") or {}).get("result") or []
    if not result:
        return []
    node = result[0] or {}
    stamps = node.get("timestamp") or []
    quotes = ((node.get("indicators") or {}).get("quote") or [{}])[0] or {}
    opens, highs = quotes.get("open") or [], quotes.get("high") or []
    lows, closes = quotes.get("low") or [], quotes.get("close") or []
    vols = quotes.get("volume") or []

    def at(seq, i):
        v = seq[i] if i < len(seq) else None
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    rows = []
    for i, ts in enumerate(stamps):
        close = at(closes, i)
        if close is None:          # 停牌/无成交，整根丢弃
            continue
        rows.append({
            "date": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
            "open": at(opens, i), "high": at(highs, i),
            "low": at(lows, i), "close": close, "volume": at(vols, i),
        })
    return rows


def kline(symbol: str, period: str = "1d", rng: str = "1y") -> list[dict]:
    """取历史 K 线。period/rng 非法值回落到默认，不抛。"""
    p = period if period in _PERIODS else "1d"
    r_ = rng if rng in _RANGES else "1y"
    resp = yahoo_get(_CHART_URL.format(symbol=symbol.strip().upper()),
                     params={"interval": p, "range": r_})
    resp.raise_for_status()
    return parse_yahoo_chart(resp.json())
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_kline.py -v -m "not live"`
Expected: 3 passed, 1 deselected

- [ ] **Step 5: 跑联网冒烟**

Run: `.venv/Scripts/pytest tests/test_usdata_kline.py -v -m live`
Expected: 1 passed

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/kline.py backend/tests/test_usdata_kline.py
git commit -m "feat(usdata): 历史 K 线（Yahoo chart）"
```

---

### Task 5: 基本面与分析师预期

**Files:**
- Create: `backend/usdata/fundamentals.py`
- Test: `backend/tests/test_usdata_fundamentals.py`

**Interfaces:**
- Consumes: `usdata.http.yahoo_get`
- Produces:
  - `parse_valuation(summary: dict) -> dict` —— 纯解析。键：`pe_ttm,pe_forward,pb,ps,peg,ev_ebitda,dividend_yield,market_cap`
  - `parse_analyst(summary: dict) -> dict` —— 键：`target_mean,target_high,target_low,recommendation,analyst_count`
  - `valuation(symbol: str) -> dict`
  - `analyst(symbol: str) -> dict`
  - `profile(symbol: str) -> dict` —— 键：`name,sector,industry,employees,country,website,summary`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_fundamentals.py`：

```python
"""基本面解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import fundamentals as f


def _summary():
    return {
        "summaryDetail": {
            "trailingPE": {"raw": 32.15}, "priceToSalesTrailing12Months": {"raw": 8.4},
            "dividendYield": {"raw": 0.0044}, "marketCap": {"raw": 3020000000000},
        },
        "defaultKeyStatistics": {
            "forwardPE": {"raw": 28.6}, "priceToBook": {"raw": 46.2},
            "pegRatio": {"raw": 2.9}, "enterpriseToEbitda": {"raw": 24.1},
        },
        "financialData": {
            "targetMeanPrice": {"raw": 215.0}, "targetHighPrice": {"raw": 250.0},
            "targetLowPrice": {"raw": 170.0},
            "recommendationKey": "buy", "numberOfAnalystOpinions": {"raw": 41},
        },
        "assetProfile": {
            "sector": "Technology", "industry": "Consumer Electronics",
            "fullTimeEmployees": 161000, "country": "United States",
            "website": "https://www.apple.com", "longBusinessSummary": "Apple Inc. designs...",
        },
    }


def test_parse_valuation_unwraps_raw():
    out = f.parse_valuation(_summary())
    assert out["pe_ttm"] == pytest.approx(32.15)
    assert out["pe_forward"] == pytest.approx(28.6)
    assert out["pb"] == pytest.approx(46.2)
    assert out["dividend_yield"] == pytest.approx(0.0044)
    assert out["market_cap"] == 3020000000000


def test_parse_valuation_missing_modules():
    """模块缺失（部分票没有 defaultKeyStatistics）必须给 None 而不是抛。"""
    out = f.parse_valuation({})
    assert out["pe_ttm"] is None
    assert out["peg"] is None


def test_parse_analyst():
    out = f.parse_analyst(_summary())
    assert out["target_mean"] == pytest.approx(215.0)
    assert out["recommendation"] == "buy"
    assert out["analyst_count"] == 41


def test_parse_analyst_no_coverage():
    out = f.parse_analyst({"financialData": {}})
    assert out["target_mean"] is None
    assert out["analyst_count"] is None


@pytest.mark.live
def test_valuation_live():
    out = f.valuation("AAPL")
    assert out["pe_ttm"] and out["pe_ttm"] > 0
    assert out["market_cap"] > 0


@pytest.mark.live
def test_profile_live():
    out = f.profile("AAPL")
    assert out["sector"] == "Technology"
    assert out["summary"]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_fundamentals.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.fundamentals'`

- [ ] **Step 3: 实现 fundamentals.py**

创建 `backend/usdata/fundamentals.py`：

```python
"""估值、分析师一致预期、公司概况 —— Yahoo quoteSummary。

Yahoo 的数值字段是 {"raw": 32.15, "fmt": "32.15"} 这种包装结构，
且不同票返回的模块集合不一致（小盘股常缺 defaultKeyStatistics）。
_raw() 统一解包并容忍缺失，避免每处都写一遍 .get().get()。
"""

from __future__ import annotations

from .http import yahoo_get

_SUMMARY_URL = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/{symbol}"

_VALUATION_MODULES = ["summaryDetail", "defaultKeyStatistics", "financialData"]
_PROFILE_MODULES = ["assetProfile"]


def _raw(summary: dict, module: str, key: str):
    """取 summary[module][key]，自动解开 {"raw": ...} 包装。缺失返回 None。"""
    node = (summary or {}).get(module)
    if not isinstance(node, dict):
        return None
    v = node.get(key)
    if isinstance(v, dict):
        v = v.get("raw")
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float, str)) else None


def parse_valuation(summary: dict) -> dict:
    return {
        "pe_ttm": _raw(summary, "summaryDetail", "trailingPE"),
        "pe_forward": _raw(summary, "defaultKeyStatistics", "forwardPE"),
        "pb": _raw(summary, "defaultKeyStatistics", "priceToBook"),
        "ps": _raw(summary, "summaryDetail", "priceToSalesTrailing12Months"),
        "peg": _raw(summary, "defaultKeyStatistics", "pegRatio"),
        "ev_ebitda": _raw(summary, "defaultKeyStatistics", "enterpriseToEbitda"),
        "dividend_yield": _raw(summary, "summaryDetail", "dividendYield"),
        "market_cap": _raw(summary, "summaryDetail", "marketCap"),
    }


def parse_analyst(summary: dict) -> dict:
    return {
        "target_mean": _raw(summary, "financialData", "targetMeanPrice"),
        "target_high": _raw(summary, "financialData", "targetHighPrice"),
        "target_low": _raw(summary, "financialData", "targetLowPrice"),
        "recommendation": _raw(summary, "financialData", "recommendationKey"),
        "analyst_count": _raw(summary, "financialData", "numberOfAnalystOpinions"),
    }


def parse_profile(summary: dict) -> dict:
    return {
        "sector": _raw(summary, "assetProfile", "sector"),
        "industry": _raw(summary, "assetProfile", "industry"),
        "employees": _raw(summary, "assetProfile", "fullTimeEmployees"),
        "country": _raw(summary, "assetProfile", "country"),
        "website": _raw(summary, "assetProfile", "website"),
        "summary": _raw(summary, "assetProfile", "longBusinessSummary"),
    }


def _fetch_summary(symbol: str, modules: list[str]) -> dict:
    r = yahoo_get(_SUMMARY_URL.format(symbol=symbol.strip().upper()),
                  params={"modules": ",".join(modules)})
    r.raise_for_status()
    result = (((r.json() or {}).get("quoteSummary") or {}).get("result") or [])
    return result[0] if result else {}


def valuation(symbol: str) -> dict:
    return parse_valuation(_fetch_summary(symbol, _VALUATION_MODULES))


def analyst(symbol: str) -> dict:
    return parse_analyst(_fetch_summary(symbol, _VALUATION_MODULES))


def profile(symbol: str) -> dict:
    out = parse_profile(_fetch_summary(symbol, _PROFILE_MODULES))
    out["name"] = symbol.strip().upper()
    return out
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_fundamentals.py -v -m "not live"`
Expected: 4 passed, 2 deselected

- [ ] **Step 5: 跑联网冒烟**

Run: `.venv/Scripts/pytest tests/test_usdata_fundamentals.py -v -m live`
Expected: 2 passed

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/fundamentals.py backend/tests/test_usdata_fundamentals.py
git commit -m "feat(usdata): 估值、分析师预期、公司概况"
```

---

### Task 6: SEC 申报流（ticker→CIK、submissions）

**Files:**
- Create: `backend/usdata/sec.py`
- Test: `backend/tests/test_usdata_sec.py`

**Interfaces:**
- Consumes: `usdata.http.sec_get`
- Produces:
  - `cik_for(ticker: str) -> str | None` —— 返回 10 位补零 CIK 字符串
  - `parse_filings(raw: dict, forms: list[str] | None, limit: int) -> list[dict]` —— 纯解析。每条键：`form,filed,accession,title,url`
  - `filings(ticker: str, forms: list[str] | None = None, limit: int = 20) -> list[dict]`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_sec.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_sec.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.sec'`

- [ ] **Step 3: 实现 sec.py**

创建 `backend/usdata/sec.py`：

```python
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
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_sec.py -v -m "not live"`
Expected: 5 passed, 2 deselected

- [ ] **Step 5: 配好 SEC_CONTACT 后跑联网冒烟**

先确认 `backend/.env` 已写入真实 `SEC_CONTACT`，然后：

Run: `.venv/Scripts/pytest tests/test_usdata_sec.py -v -m live`
Expected: 2 passed

若报 `MissingContact`，说明 .env 未被加载——`app.py` 用 uvicorn 启动时会加载，但 pytest 不会。在 `backend/conftest.py` 的 `pytest_configure` 之前补一行手动加载即可（Task 9 会统一处理）；临时可用 `SEC_CONTACT="Your Name your@email.com" .venv/Scripts/pytest ...`。

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/sec.py backend/tests/test_usdata_sec.py
git commit -m "feat(usdata): SEC EDGAR 申报流与 ticker-CIK 映射"
```

---

### Task 7: SEC XBRL 财务数据、全市场筛选与全文检索

**Files:**
- Modify: `backend/usdata/sec.py`（追加，不改动 Task 6 已有函数）
- Test: `backend/tests/test_usdata_sec_xbrl.py`

**Interfaces:**
- Consumes: `usdata.sec.cik_for`, `usdata.http.sec_get`
- Produces:
  - `parse_concept(raw: dict, unit: str = "USD", limit: int = 12) -> list[dict]` —— 纯解析。每条键：`end,val,fy,fp,form,filed`
  - `concept(ticker: str, tag: str, unit: str = "USD", limit: int = 12) -> list[dict]`
  - `financial_trend(ticker: str, limit: int = 8) -> dict` —— 键为指标名（`revenue,net_income,eps_diluted,assets,liabilities,operating_cash_flow`），值为 `parse_concept` 列表
  - `frames(tag: str, period: str, unit: str = "USD") -> list[dict]` —— 全市场横截面，每条键：`cik,name,val`
  - `parse_fulltext(raw: dict, limit: int) -> list[dict]` —— 纯解析。每条键：`accession,doc,form,filed,company,cik`
  - `fulltext_search(q: str, forms: list[str] | None = None, limit: int = 20) -> list[dict]` —— 全文检索 2001 至今申报正文

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_sec_xbrl.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_sec_xbrl.py -v -m "not live"`
Expected: FAIL —— `AttributeError: module 'usdata.sec' has no attribute 'parse_concept'`

- [ ] **Step 3: 追加实现到 sec.py**

在 `backend/usdata/sec.py` 末尾追加：

```python
# ---------------------------------------------------------------------------
# XBRL —— 结构化财务数据与全市场横截面
# ---------------------------------------------------------------------------

_CONCEPT_URL = ("https://data.sec.gov/api/xbrl/companyconcept/"
                "CIK{cik}/us-gaap/{tag}.json")
_FRAMES_URL = "https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/{unit}/{period}.json"

# 长期基本面关注的六项。tag 用 us-gaap 标准标签；不同公司可能用别名，
# 故每项给一组候选，取第一个有数据的。
_TREND_TAGS = {
    "revenue": ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"),
    "net_income": ("NetIncomeLoss",),
    "eps_diluted": ("EarningsPerShareDiluted",),
    "assets": ("Assets",),
    "liabilities": ("Liabilities",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
}
_TREND_UNITS = {"eps_diluted": "USD/shares"}


def parse_concept(raw: dict, unit: str = "USD", limit: int = 12) -> list[dict]:
    """companyconcept 响应 → 按报告期降序、去重的序列。

    同一报告期会在多份申报里重复出现（10-K 报一次，之后的 10-Q 比较期再报一次）。
    按 end 去重、保留 filed 最早的那条（首次正式披露），否则趋势序列会有重复点。
    """
    rows = ((raw or {}).get("units") or {}).get(unit) or []
    by_end: dict[str, dict] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        end, val = r.get("end"), r.get("val")
        if not end or not isinstance(val, (int, float)) or isinstance(val, bool):
            continue
        prev = by_end.get(end)
        if prev is None or str(r.get("filed") or "") < str(prev.get("filed") or ""):
            by_end[end] = {
                "end": end, "val": val, "fy": r.get("fy"),
                "fp": r.get("fp"), "form": r.get("form"), "filed": r.get("filed"),
            }
    out = sorted(by_end.values(), key=lambda x: x["end"], reverse=True)
    return out[:limit]


def concept(ticker: str, tag: str, unit: str = "USD",
            limit: int = 12) -> list[dict]:
    """取单个 XBRL 标签的历史序列。标签不存在返回空列表，不抛。"""
    cik = cik_for(ticker)
    if not cik:
        return []
    r = sec_get(_CONCEPT_URL.format(cik=cik, tag=tag))
    if r.status_code == 404:      # 该公司没报这个标签，属正常
        return []
    r.raise_for_status()
    return parse_concept(r.json(), unit, limit)


def financial_trend(ticker: str, limit: int = 8) -> dict:
    """六项核心财务指标的多期趋势。某项取不到就是空列表，不影响其余。"""
    out: dict[str, list[dict]] = {}
    for name, tags in _TREND_TAGS.items():
        unit = _TREND_UNITS.get(name, "USD")
        rows: list[dict] = []
        for tag in tags:
            rows = concept(ticker, tag, unit, limit)
            if rows:
                break
        out[name] = rows
    return out


def frames(tag: str, period: str, unit: str = "USD") -> list[dict]:
    """全市场横截面：一个标签一次拿回所有申报公司。period 形如 'CY2024Q1I' 或 'CY2023'。

    ⚠️ 单次响应可能上千条（实测 1,842~5,309 家），调用方自行筛选与截断。
    """
    r = sec_get(_FRAMES_URL.format(tag=tag, unit=unit, period=period))
    if r.status_code == 404:
        return []
    r.raise_for_status()
    rows = (r.json() or {}).get("data") or []
    out = []
    for x in rows:
        if not isinstance(x, dict):
            continue
        val = x.get("val")
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            out.append({"cik": x.get("cik"), "name": x.get("entityName"), "val": val})
    return out


# ---------------------------------------------------------------------------
# 全文检索 —— EDGAR FTS，覆盖 2001 至今的申报正文
# ---------------------------------------------------------------------------

_FTS_URL = "https://efts.sec.gov/LATEST/search-index"


def parse_fulltext(raw: dict, limit: int) -> list[dict]:
    """FTS 响应 → 命中列表。

    _id 的格式是 '<accession>:<主文档名>'，需要拆开才能拼出可访问的 Archives 链接。
    """
    hits = ((raw or {}).get("hits") or {}).get("hits") or []
    out = []
    for h in hits[:limit]:
        if not isinstance(h, dict):
            continue
        raw_id = str(h.get("_id") or "")
        accession, _, doc = raw_id.partition(":")
        src = h.get("_source") or {}
        forms = src.get("root_forms") or []
        names = src.get("display_names") or []
        ciks = src.get("ciks") or []
        out.append({
            "accession": accession,
            "doc": doc,
            "form": forms[0] if forms else None,
            "filed": src.get("file_date"),
            "company": names[0] if names else None,
            "cik": ciks[0] if ciks else None,
        })
    return out


def fulltext_search(q: str, forms: list[str] | None = None,
                    limit: int = 20) -> list[dict]:
    """申报正文全文检索（2001 至今）。q 用引号包裹可做精确短语匹配。"""
    params = {"q": q}
    if forms:
        params["forms"] = ",".join(forms)
    r = sec_get(_FTS_URL, params=params)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return parse_fulltext(r.json(), limit)
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_sec_xbrl.py -v -m "not live"`
Expected: 7 passed, 3 deselected

- [ ] **Step 5: 跑联网冒烟**

Run: `.venv/Scripts/pytest tests/test_usdata_sec_xbrl.py -v -m live`
Expected: 3 passed

若 `test_fulltext_search_live` 失败并返回非 200，先手工确认端点是否变更：
`.venv/Scripts/python -c "from usdata.http import sec_get; r=sec_get('https://efts.sec.gov/LATEST/search-index', {'q':'climate'}); print(r.status_code, r.text[:200])"`

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/sec.py backend/tests/test_usdata_sec_xbrl.py
git commit -m "feat(usdata): SEC XBRL 财务趋势、全市场横截面与申报全文检索"
```

---

### Task 8: 宏观数据（美债曲线 / COT / 财报日历）

**Files:**
- Create: `backend/usdata/macro.py`
- Test: `backend/tests/test_usdata_macro.py`

**Interfaces:**
- Consumes: `usdata.http.plain_get`
- Produces:
  - `parse_yield_curve(csv_text: str, limit: int = 30) -> list[dict]` —— 纯解析。每条键：`date` 加各期限（`1mo,3mo,6mo,1y,2y,5y,10y,30y`）
  - `yield_curve(year: int | None = None, limit: int = 30) -> list[dict]`
  - `cot(limit: int = 20, market_contains: str | None = None) -> list[dict]`
  - `earnings_calendar(date: str | None = None) -> list[dict]` —— 每条键：`symbol,name,time,eps_forecast`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_macro.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_macro.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.macro'`

- [ ] **Step 3: 实现 macro.py**

创建 `backend/usdata/macro.py`：

```python
"""宏观 —— 美债收益率曲线（Treasury）、COT 持仓（CFTC）、财报日历（Nasdaq）。

Treasury 与 CFTC 是 S 级源（政府数据，可商用可再分发）；Nasdaq 财报日历是 C 级，
仅供个人研究使用。
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from .http import plain_get

_TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all"
    "?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
)
_CFTC_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
_NASDAQ_EARNINGS_URL = "https://api.nasdaq.com/api/calendar/earnings"

# CSV 表头 → 我们的字段名。财政部表头带空格且大小写不稳，统一规范化后再查表。
_TENORS = {
    "1 mo": "1mo", "3 mo": "3mo", "6 mo": "6mo", "1 yr": "1y",
    "2 yr": "2y", "5 yr": "5y", "10 yr": "10y", "30 yr": "30y",
}


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_yield_curve(csv_text: str, limit: int = 30) -> list[dict]:
    """财政部 CSV → 按日期降序的收益率曲线。日期从 MM/DD/YYYY 转 YYYY-MM-DD。"""
    if not (csv_text or "").strip():
        return []
    rows = []
    for r in csv.DictReader(io.StringIO(csv_text)):
        raw_date = (r.get("Date") or "").strip()
        if not raw_date:
            continue
        try:
            d = datetime.strptime(raw_date, "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue
        row = {"date": d}
        for header, value in r.items():
            key = _TENORS.get((header or "").strip().lower())
            if key:
                row[key] = _f((value or "").strip())
        rows.append(row)
    rows.sort(key=lambda x: x["date"], reverse=True)
    return rows[:limit]


def yield_curve(year: int | None = None, limit: int = 30) -> list[dict]:
    """美债收益率曲线（1M~30Y，每日）。不传年份取当年。"""
    y = year or datetime.now(tz=timezone.utc).year
    r = plain_get(_TREASURY_URL.format(year=y))
    r.raise_for_status()
    return parse_yield_curve(r.text, limit)


def cot(limit: int = 20, market_contains: str | None = None) -> list[dict]:
    """CFTC 持仓报告（COT）。market_contains 按合约名模糊筛选。"""
    params = {"$limit": limit, "$order": "report_date_as_yyyy_mm_dd DESC"}
    if market_contains:
        params["$where"] = (
            f"upper(contract_market_name) like upper('%{market_contains}%')")
    r = plain_get(_CFTC_URL, params=params)
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else []


def earnings_calendar(date: str | None = None) -> list[dict]:
    """Nasdaq 财报日历。date 形如 YYYY-MM-DD，不传取今天（UTC）。"""
    d = date or datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
    r = plain_get(_NASDAQ_EARNINGS_URL, params={"date": d},
                  headers={"Accept": "application/json"})
    r.raise_for_status()
    rows = (((r.json() or {}).get("data") or {}).get("rows")) or []
    out = []
    for x in rows:
        if not isinstance(x, dict):
            continue
        out.append({
            "symbol": x.get("symbol"), "name": x.get("name"),
            "time": x.get("time"), "eps_forecast": x.get("epsForecast"),
        })
    return out
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_macro.py -v -m "not live"`
Expected: 5 passed, 2 deselected

- [ ] **Step 5: 跑联网冒烟**

Run: `.venv/Scripts/pytest tests/test_usdata_macro.py -v -m live`
Expected: 2 passed

- [ ] **Step 6: 提交**

```bash
git add backend/usdata/macro.py backend/tests/test_usdata_macro.py
git commit -m "feat(usdata): 宏观数据——美债曲线、CFTC COT、财报日历"
```

---

### Task 9: 估值历史分位（自算）与 conftest 加载 .env

**Files:**
- Create: `backend/usdata/percentile.py`
- Modify: `backend/conftest.py`（在 `pytest_configure` 上方追加 .env 加载）
- Test: `backend/tests/test_usdata_percentile.py`

**Interfaces:**
- Consumes: `usdata.kline.kline`, `usdata.sec.concept`
- Produces:
  - `percentile_of(series: list[float], current: float) -> float | None` —— 纯计算，返回 0~100；序列为空返回 None
  - `bands(series: list[float]) -> dict` —— 键：`p20,p50,p80,min,max`
  - `pe_percentile(ticker: str, years: int = 5) -> dict` —— 键：`current_pe,percentile,p20,p50,p80,samples`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_usdata_percentile.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest tests/test_usdata_percentile.py -v -m "not live"`
Expected: FAIL —— `ModuleNotFoundError: No module named 'usdata.percentile'`

- [ ] **Step 3: 实现 percentile.py**

创建 `backend/usdata/percentile.py`：

```python
"""估值历史分位 —— 美股无免费的现成分位接口，自算。

做法：历史日线收盘价 ÷ 对应时点的 TTM EPS = 逐日 PE，再求当前值在该分布中的位置。
EPS 用 SEC XBRL 的稀疏季度点，按日期「向前填充」到每个交易日
（某日的 TTM EPS = 该日之前最近一次已披露的四个季度之和）。

⚠️ 这是近似：真实 TTM EPS 的切换点是财报披露日而非报告期末，此处用 filed 日期对齐，
已是免费数据能做到的最好精度。
"""

from __future__ import annotations

from .kline import kline
from .sec import concept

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
    """(披露日, TTM EPS) 升序列表。用季度稀释 EPS 滚动四期求和。"""
    rows = concept(ticker, "EarningsPerShareDiluted", "USD/shares", limit=60)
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
```

- [ ] **Step 4: 跑离线测试确认通过**

Run: `.venv/Scripts/pytest tests/test_usdata_percentile.py -v -m "not live"`
Expected: 6 passed, 1 deselected

- [ ] **Step 5: 让 pytest 加载 .env**

修改 `backend/conftest.py`，在 `def pytest_configure` 之前追加：

```python
# .env 加载：uvicorn 启动时会读，但 pytest 不会。SEC 相关的 live 测试需要
# SEC_CONTACT，否则会以 MissingContact 失败，看起来像代码 bug 而不是配置缺失。
_ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_ENV_FILE):
    with open(_ENV_FILE, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())
```

- [ ] **Step 6: 跑联网冒烟**

Run: `.venv/Scripts/pytest tests/test_usdata_percentile.py -v -m live`
Expected: 1 passed

- [ ] **Step 7: 全量回归**

Run: `.venv/Scripts/pytest tests/ -v -m "not live"`
Expected: 全部 usdata 测试通过（A 股原有测试此时仍在，也应通过——本计划未动它们）

Run: `.venv/Scripts/pytest tests/ -v -m live -k usdata`
Expected: 全部 usdata live 测试通过

- [ ] **Step 8: 提交**

```bash
git add backend/usdata/percentile.py backend/tests/test_usdata_percentile.py backend/conftest.py
git commit -m "feat(usdata): 估值历史分位自算 + pytest 加载 .env"
```

---

## 完成标准

本计划完成后应达到：

- `backend/usdata/` 下八个功能模块（`http` `indicators` `quote` `kline` `fundamentals` `sec` `macro` `percentile`）加包入口 `__init__.py` 全部就位
- `pytest -m "not live"` 全绿，覆盖所有纯解析与纯计算逻辑
- `pytest -m live` 全绿，证明六个数据源（Yahoo / SEC / Treasury / CFTC / Nasdaq）在阿布扎比网络下真实可达
- 此时数据层已可独立使用，但尚未接入 `tools.py` / API 路由 / 前端——那是后续两份计划的事

## 后续计划

- **Plan 2 · 工具层与 AI 适配**：把 usdata 能力注册进 `tools.py`（新工具集）、重建 `debate.py` 的 13 项美股事实档案、`app.py` 换成美股路由、MCP server 自动继承。交付物：可用对话与 MCP 做完整美股研究。
- **Plan 3 · 前端改造与 A 股移除**：首页改长期持有导向、个股页重构、板块中心换 ETF、资讯雷达换源，最后集中删除 `astock.py` / `gstock.py` 及全部 A 股页面与路由。

两份计划都依赖本计划产出的实际函数签名，故待本计划落地后再写，避免凭空约定接口。
