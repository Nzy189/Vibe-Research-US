"""辩论历史存储单测。conftest 已把 VR_DATA_DIR 指到临时目录，不会碰真实数据。"""
import pytest
from fastapi.testclient import TestClient

import app as app_module
import debate as debate_layer
import debate_history

client = TestClient(app_module.app)

_STAGES = [
    {"stage": "bull", "label": "多方研究员", "content": "看多理由"},
    {"stage": "bear", "label": "空方研究员", "content": "看空理由"},
    {"stage": "referee", "label": "中立主持", "content": "分歧总结"},
]


def test_save_then_list_then_get():
    summary = debate_history.save_debate("AAPL", 1, _STAGES)
    assert summary["code"] == "AAPL"
    assert summary["id"]

    items = debate_history.list_debates()
    assert any(x["id"] == summary["id"] for x in items)

    full = debate_history.get_debate(summary["id"])
    assert full["code"] == "AAPL"
    assert full["stages"] == _STAGES


def test_list_sorted_newest_first():
    a = debate_history.save_debate("AAPL", 1, _STAGES)
    b = debate_history.save_debate("MSFT", 1, _STAGES)
    items = debate_history.list_debates()
    ids = [x["id"] for x in items]
    assert ids.index(b["id"]) < ids.index(a["id"])


def test_get_unknown_id_returns_none():
    assert debate_history.get_debate("not-a-real-id") is None


def test_get_rejects_path_traversal():
    """id 直接拼进文件名——不挡穿越就能读到 index.json 之外的任意文件。"""
    assert debate_history.get_debate("../../etc/passwd") is None
    assert debate_history.get_debate("..\\..\\windows\\system32") is None


def test_delete_removes_from_index_and_disk():
    summary = debate_history.save_debate("NVDA", 1, _STAGES)
    assert debate_history.delete_debate(summary["id"]) is True
    assert debate_history.get_debate(summary["id"]) is None
    assert not any(x["id"] == summary["id"] for x in debate_history.list_debates())


def test_delete_unknown_id_returns_false():
    assert debate_history.delete_debate("not-a-real-id") is False


def test_run_debate_stream_saves_on_success(monkeypatch):
    """辩论跑完必须自动落盘——这是本功能的核心契约，不能只靠调用方手动存。"""
    saved = {}
    monkeypatch.setattr(debate_history, "save_debate",
                        lambda code, rounds, stages: saved.update(
                            code=code, rounds=rounds, stages=stages))
    monkeypatch.setattr(debate_layer, "collect_dossier", lambda code: _fake_dossier())
    monkeypatch.setattr(debate_layer.chat, "_call_llm_stream", lambda *a, **k: _FakeResp())
    monkeypatch.setattr(debate_layer.chat, "_iter_sse_deltas", lambda r: [{"content": "x"}])

    cfg = {"provider": "openai", "model": "gpt", "baseURL": "http://x", "apiKey": "k"}
    list(debate_layer.run_debate_stream(cfg, "AAPL", 1))

    assert saved.get("code") == "AAPL"
    assert saved.get("rounds") == 1
    assert len(saved.get("stages", [])) == 3          # bull / bear / referee
    assert all("label" in s for s in saved["stages"])  # save_debate 需要 label 字段


def test_run_debate_stream_skips_save_when_all_stages_fail(monkeypatch):
    """全部角色都失败时 transcript 为空，不该存一条空记录。"""
    called = []
    monkeypatch.setattr(debate_history, "save_debate", lambda *a, **k: called.append(1))
    monkeypatch.setattr(debate_layer, "collect_dossier", lambda code: _fake_dossier())

    def boom(*a, **k):
        raise RuntimeError("上游挂了")
    monkeypatch.setattr(debate_layer.chat, "_call_llm_stream", boom)

    cfg = {"provider": "openai", "model": "gpt", "baseURL": "http://x", "apiKey": "k"}
    list(debate_layer.run_debate_stream(cfg, "AAPL", 1))
    assert called == []


def _fake_dossier():
    yield {"type": "dossier_progress", "title": "实时行情", "ok": True, "loaded": 1, "total": 1}
    return {"code": "AAPL", "sections": [{"title": "实时行情", "tool": "query_quote", "data": {"price": 1}}],
            "missing": []}


class _FakeResp:
    pass


# ---- API 路由 ----

def test_route_list_debates():
    debate_history.save_debate("TSLA", 1, _STAGES)
    r = client.get("/api/debates")
    assert r.status_code == 200
    assert any(x["code"] == "TSLA" for x in r.json()["data"])


def test_route_get_debate():
    summary = debate_history.save_debate("GOOGL", 1, _STAGES)
    r = client.get(f"/api/debates/{summary['id']}")
    assert r.status_code == 200
    assert r.json()["data"]["code"] == "GOOGL"


def test_route_get_debate_404():
    assert client.get("/api/debates/does-not-exist").status_code == 404


def test_route_delete_debate():
    summary = debate_history.save_debate("AMZN", 1, _STAGES)
    r = client.delete(f"/api/debates/{summary['id']}")
    assert r.status_code == 200 and r.json()["data"]["ok"] is True
    assert client.get(f"/api/debates/{summary['id']}").status_code == 404
