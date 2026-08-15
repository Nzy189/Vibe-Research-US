"""美股工具层单测。

重点不是验证数据正确（那是 usdata 各模块自己的测试），而是验证**工具层契约**：
- 工具清单里没有 A 股残留
- 每个声明的工具都有 handler，反之亦然（少一边就是运行时才发现的 KeyError）
- 任何异常都转成 {"error": ...}，不抛出——工具循环靠这个不中断
"""
import pytest

import tools


def test_no_a_share_tools_remain():
    leftovers = {"query_dragon_tiger", "query_lockup", "query_investor_qa",
                 "query_margin", "query_holders", "query_block_trade",
                 "query_concepts", "query_industry_comparison",
                 "query_industry_reports", "query_news_radar",
                 "query_global_stock", "query_hk_cashflow", "query_dividend"}
    assert not (leftovers & set(tools.TOOL_NAMES))


def test_expected_us_tools_present():
    expected = {
        "query_quote", "query_valuation", "query_valuation_percentile",
        "query_analyst", "query_profile", "query_kline", "query_technicals",
        "query_financials", "query_xbrl", "query_filings", "query_fulltext",
        "query_screener", "query_news", "query_market", "query_yield_curve",
        "query_cot", "query_earnings_calendar",
    }
    assert expected <= set(tools.TOOL_NAMES)


def test_every_declared_tool_has_handler():
    """声明与实现必须一一对应，否则模型调到了才在运行时炸。"""
    assert set(tools.TOOL_NAMES) == set(tools._HANDLERS)


def test_schema_descriptions_mention_us_ticker():
    """schema 描述若还写着「6 位 A 股代码」，模型会照着传 600519。"""
    for t in tools.TOOLS:
        desc = str(t["function"]["parameters"])
        assert "A 股" not in desc and "6 位" not in desc


def test_unknown_tool_returns_error_not_raise():
    out = tools.exec_tool("no_such_tool", {})
    assert "error" in out


def test_handler_exception_becomes_error(monkeypatch):
    def boom(_a):
        raise RuntimeError("上游炸了")

    monkeypatch.setitem(tools._HANDLERS, "query_quote", boom)
    out = tools.exec_tool("query_quote", {"symbols": ["AAPL"]})
    assert "error" in out and "上游炸了" in out["error"]


def test_missing_required_arg_becomes_error():
    out = tools.exec_tool("query_valuation", {})
    assert "error" in out


@pytest.mark.live
def test_query_quote_live():
    out = tools.exec_tool("query_quote", {"symbols": ["AAPL"]})
    assert "AAPL" in out and out["AAPL"]["price"] > 0


@pytest.mark.live
def test_query_technicals_live():
    out = tools.exec_tool("query_technicals", {"symbol": "AAPL"})
    assert out["rsi14"] is not None
    assert out["ma20"] is not None


@pytest.mark.live
def test_query_financials_live():
    out = tools.exec_tool("query_financials", {"symbol": "AAPL"})
    assert out["revenue"]
