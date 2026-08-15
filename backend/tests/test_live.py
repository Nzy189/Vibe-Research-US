"""联网冒烟测（`-m live`）—— 核对数据源 shape。

A 股与港股相关的 live 测已随 astock / gstock 一并移除；美股各层的联网验证
见 tests/test_usdata_*.py，覆盖更全（行情 / K线 / 基本面 / SEC / 宏观 / 分位）。
本文件仅保留与市场无关的联通性检查。
"""
import pytest

from fastapi.testclient import TestClient

import app as app_module

client = TestClient(app_module.app)


@pytest.mark.live
def test_health_live():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True


@pytest.mark.live
def test_market_overview_live():
    """总览是首页的地基，挂了整个首页空白，值得单独盯。"""
    r = client.get("/api/market/overview")
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["indices"] and d["sectors"]
    assert d["session"] in ("pre", "open", "after", "closed")
