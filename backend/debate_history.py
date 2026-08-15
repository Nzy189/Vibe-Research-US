"""辩论历史存储 —— 本地 JSON 文件，跟持仓/研报同一套存储模式。

设计：
- 索引文件（index.json）存摘要，单条辩论内容存独立文件（{id}.json）
- 列表只读索引，详情才读完整文件
- threading.Lock 保护写操作，os.replace 原子写入
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

_DATA_DIR = Path(os.environ.get("VR_DATA_DIR") or Path.home() / ".vibe-research")
_DEBATES_DIR = _DATA_DIR / "debates"
_INDEX = _DEBATES_DIR / "index.json"
_LOCK = threading.Lock()


def _ensure_dir() -> None:
    _DEBATES_DIR.mkdir(parents=True, exist_ok=True)


def _load_index() -> list[dict]:
    if not _INDEX.exists():
        return []
    try:
        data = json.loads(_INDEX.read_text("utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _save_index(items: list[dict]) -> None:
    _ensure_dir()
    tmp = _INDEX.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, _INDEX)


def save_debate(code: str, rounds: int, stages: list[dict]) -> dict:
    """保存一场辩论，返回摘要元数据。
    
    stages 格式：[{"stage": "bull", "label": "多方研究员", "content": "..."}, ...]
    """
    debate_id = f"{int(time.time() * 1000)}-{code}"
    record = {
        "id": debate_id,
        "code": code,
        "rounds": rounds,
        "ts": int(time.time() * 1000),
        "stages": stages,
    }
    
    # 存完整内容到单独文件
    _ensure_dir()
    content_file = _DEBATES_DIR / f"{debate_id}.json"
    content_file.write_text(
        json.dumps(record, ensure_ascii=False, indent=2), "utf-8"
    )
    
    # 更新索引（只存摘要）
    summary = {"id": debate_id, "code": code, "rounds": rounds, "ts": record["ts"]}
    with _LOCK:
        items = _load_index()
        items.insert(0, summary)  # 新记录置顶
        _save_index(items)
    
    return summary


def list_debates() -> list[dict]:
    """按时间倒序返回辩论摘要列表。"""
    return sorted(_load_index(), key=lambda r: r.get("ts", 0), reverse=True)


def get_debate(debate_id: str) -> dict | None:
    """按 ID 读取完整辩论记录。"""
    # 验证 ID 格式，防止路径穿越
    if not debate_id or "/" in debate_id or "\\" in debate_id:
        return None
    
    content_file = _DEBATES_DIR / f"{debate_id}.json"
    if not content_file.exists():
        return None
    try:
        return json.loads(content_file.read_text("utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def delete_debate(debate_id: str) -> bool:
    """删除一条辩论记录。"""
    # 验证 ID 格式
    if not debate_id or "/" in debate_id or "\\" in debate_id:
        return False
    
    with _LOCK:
        items = _load_index()
        hit = next((r for r in items if r.get("id") == debate_id), None)
        if hit is None:
            return False
        
        # 删除内容文件
        content_file = _DEBATES_DIR / f"{debate_id}.json"
        try:
            content_file.unlink(missing_ok=True)
        except OSError:
            pass
        
        # 更新索引
        _save_index([r for r in items if r.get("id") != debate_id])
    return True
