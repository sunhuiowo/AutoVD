"""断点续传工具"""
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Set


class Checkpoint:
    """
    断点续传管理器。
    将已完成的文件集合持久化到 .checkpoint.json，
    支持中断后从上次完成位置继续。
    """

    def __init__(self, checkpoint_path: Path):
        self._path = checkpoint_path
        self._data: Dict[str, Any] = self._load()
        # 维护内存中的 set 缓存，避免每次 is_done 都转 set
        self._completed_set: Set[str] = set(self._data["completed"])

    def _load(self) -> Dict[str, Any]:
        if self._path.exists():
            with open(self._path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"completed": [], "meta": {}}

    def save(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # 序列化时仍用 list（保证 JSON 可读性），但内存中用 set 加速查询
        self._data["completed"] = list(self._completed_set)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def is_done(self, key: str) -> bool:
        return key in self._completed_set

    def mark_done(self, key: str):
        self._completed_set.add(key)

    def mark_done_batch(self, keys):
        for k in keys:
            self._completed_set.add(k)

    def set_meta(self, key: str, value: Any):
        self._data["meta"][key] = value

    def get_meta(self, key: str, default: Any = None) -> Any:
        return self._data["meta"].get(key, default)

    def completed_count(self) -> int:
        return len(self._completed_set)

    def reset(self):
        self._data = {"completed": [], "meta": {}}
        self._completed_set = set()
        if self._path.exists():
            self._path.unlink()
