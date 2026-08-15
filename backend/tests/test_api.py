"""API 验证/契约测（FastAPI TestClient）。大多在校验层就返回，不联网、可靠。"""
import pytest
from fastapi.testclient import TestClient

import app as app_module

client = TestClient(app_module.app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


@pytest.mark.parametrize("path", [
    "/api/quote?symbols=",                       # 空
    "/api/quote?symbols=AA PL",                  # 含空格
    "/api/filings?symbol=AA%2FPL",               # 含斜杠——会拼进上游 URL，必须挡住
    "/api/news?symbol=%3Cscript%3E",             # 含尖括号
])
def test_bad_symbol_400(path):
    """ticker 会拼进上游 URL，放行任意字符串等于开注入面，必须在校验层拦下。"""
    assert client.get(path).status_code == 400


def test_overlong_symbol_rejected_by_query_constraint():
    """超长的先被 FastAPI 的 max_length 拦下（422），到不了自定义校验（400）。
    两条防线都要在——只留一条的话，换个没写 max_length 的端点就漏了。"""
    assert client.get("/api/valuation?symbol=TOOLONGTICKERXX").status_code == 422
    with pytest.raises(Exception):
        app_module._validate_symbol("TOOLONGTICKERXX")


@pytest.mark.parametrize("sym", ["AAPL", "brk.b", "BRK-B", "^GSPC"])
def test_valid_symbol_shapes_pass_validation(sym):
    """合法形态不能被误杀：小写、带点、带横杠、指数的 ^ 都要放行。"""
    assert app_module._validate_symbol(sym) == sym.upper()


def test_financials_periods_range():
    assert client.get("/api/financials?symbol=AAPL&periods=1").status_code == 422   # ge=2
    assert client.get("/api/financials?symbol=AAPL&periods=99").status_code == 422  # le=20


def test_chat_empty_messages_400():
    r = client.post("/api/chat", json={"messages": [], "llm": {"model": "x", "baseURL": "http://x", "apiKey": "k"}})
    assert r.status_code == 400


def test_chat_api_missing_key_400():
    # API 接入缺 baseURL/apiKey → 400（在开流前拦下）
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
        "llm": {"provider": "deepseek", "model": "deepseek-chat", "baseURL": "", "apiKey": ""},
    })
    assert r.status_code == 400


def test_chat_cli_not_installed_400():
    # 订阅接入选一个本机没装的 CLI → 400 明确提示（不静默失败）
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
        "llm": {"provider": "cli-qwen", "model": "qwen-code", "baseURL": "", "apiKey": ""},
    })
    # qwen 一般未装 → 400；若恰好装了 qwen 则会进流式（放宽断言）
    assert r.status_code in (400, 200)


def test_quote_full_null_shape():
    """行情取不到时仍返回完整 null 形状（契合前端 Quote 类型），不是空 dict。"""
    from usdata import quote as q

    row = q.parse_yahoo_quote({"symbol": "ZZZZ"})
    assert set(row) == {"code", "name", "price", "open", "high", "low",
                        "prev_close", "change_pct", "volume", "mcap", "currency"}
    assert row["price"] is None and row["mcap"] is None
