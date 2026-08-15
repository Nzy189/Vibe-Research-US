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

# TLS 证书校验改走操作系统证书库。
#
# 必需，不是优化：本机（以及任何装了 Norton / 卡巴斯基 / Zscaler 等做 HTTPS 扫描的
# 环境）会由杀软充当中间人，把每个站点的证书用自己的根证书重签。该根证书在 Windows
# 证书库里受信任（所以浏览器正常），但 requests 默认只认 certifi 自带的证书包，
# 于是所有 HTTPS 请求一律 CERTIFICATE_VERIFY_FAILED。
#
# truststore 让 Python 改用系统证书库，**证书校验保持开启**——绝不能改成 verify=False，
# 那等于对所有数据源关闭中间人防护。
try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:  # 未装则退回 certifi；无中间人的环境下同样能跑
    pass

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
