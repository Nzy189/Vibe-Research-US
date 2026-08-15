"""辩论底稿的美股适配测试。

底稿是整个辩论的地基——多空双方吵的是同一份事实。参数拼错会让某一项静默变成
「未取到」，辩论照常进行但少一块事实，且不会报错，所以参数映射必须有测试盯住。
"""
import pytest

import debate


def test_dossier_spec_has_no_a_share_tools():
    names = {s[0] for s in debate._DOSSIER_SPEC}
    leftovers = {"query_fund_flow", "query_margin", "query_holders",
                 "query_lockup", "query_concepts", "query_reports",
                 "query_announcements"}
    assert not (names & leftovers)


def test_every_dossier_tool_exists_in_tools_layer():
    """底稿引用了不存在的工具 → 整项静默进缺口，且没人会发现。"""
    import tools
    for name, *_ in debate._DOSSIER_SPEC:
        assert name in tools.TOOL_NAMES, f"底稿引用了不存在的工具 {name}"


def test_tool_args_batch_quote_uses_symbols_list():
    assert debate._tool_args("query_quote", "AAPL", {}) == {"symbols": ["AAPL"]}


def test_tool_args_single_symbol_tools():
    assert debate._tool_args("query_valuation", "AAPL", {}) == {"symbol": "AAPL"}
    assert debate._tool_args("query_kline", "AAPL", {"range": "1y"}) == {
        "symbol": "AAPL", "range": "1y"}


def test_tool_args_market_tools_get_no_symbol():
    """给市场/宏观层塞 symbol 会被当成未知参数。"""
    assert debate._tool_args("query_market", "AAPL", {"scope": "sectors"}) == {"scope": "sectors"}
    assert debate._tool_args("query_yield_curve", "AAPL", {"days": 5}) == {"days": 5}
    assert "symbol" not in debate._tool_args("query_earnings_calendar", "AAPL", {})


def test_all_sections_marked_parallel():
    """usdata 的限速器是线程安全的，不再需要串行（A 股时代的遗留约束）。"""
    assert all(s[3] for s in debate._DOSSIER_SPEC)


def test_payload_empty_still_detects_shell_only_results():
    assert debate._payload_empty({"period": "近5年", "metrics": {}})
    assert not debate._payload_empty({"period": "近5年", "metrics": {"pe": 20}})


@pytest.mark.live
def test_build_dossier_live():
    d = debate.build_dossier("AAPL")
    assert d["code"] == "AAPL"
    real = [s for s in d["sections"] if not isinstance(s["data"], str)]
    assert len(real) >= 8, f"只取到 {len(real)} 项真实数据，缺口：{d['missing']}"
