# -*- coding: utf-8 -*-
"""
Vitre Photos - Recent Files Manager
Tracks recently opened images with thumbnail metadata and persists to JSON.
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtCore import QObject, Signal


class RecentManager(QObject):
    recents_changed = Signal()

    _instance: Optional["RecentManager"] = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._config_dir = Path.home() / ".config" / "vitre"
        self._recent_file = self._config_dir / "photos_recent.json"
        self._max_items = 50
        self._items: List[Dict[str, Any]] = []
        self._load()

    @classmethod
    def instance(cls) -> "RecentManager":
        if cls._instance is None:
            cls._instance = RecentManager()
        return cls._instance

    def _load(self):
        try:
            if self._recent_file.exists():
                data = json.loads(self._recent_file.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    # Filter existing files only
                    self._items = [
                        item for item in data
                        if isinstance(item, dict) and Path(item.get("path", "")).exists()
                    ]
        except Exception:
            self._items = []

    def _save(self):
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            self._recent_file.write_text(
                json.dumps(self._items, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
        except Exception:
            pass

    def add_recent(self, filepath: Path, width: int = 0, height: int = 0):
        p = Path(filepath).resolve()
        if not p.exists() or not p.is_file():
            return

        p_str = str(p)
        # Remove existing if present to move to top
        self._items = [it for it in self._items if it.get("path") != p_str]

        try:
            st = p.stat()
            size = st.st_size
            mtime = st.st_mtime
        except Exception:
            size = 0
            mtime = 0.0

        item = {
            "path": p_str,
            "name": p.name,
            "size": size,
            "mtime": mtime,
            "last_opened": time.time(),
            "width": width,
            "height": height,
        }
        self._items.insert(0, item)
        if len(self._items) > self._max_items:
            self._items = self._items[:self._max_items]

        self._save()
        self.recents_changed.emit()

    def remove_recent(self, filepath: Path):
        p_str = str(Path(filepath).resolve())
        old_len = len(self._items)
        self._items = [it for it in self._items if it.get("path") != p_str]
        if len(self._items) != old_len:
            self._save()
            self.recents_changed.emit()

    def clear_recents(self):
        if self._items:
            self._items.clear()
            self._save()
            self.recents_changed.emit()

    def get_recents(self) -> List[Dict[str, Any]]:
        # Filter on-the-fly for any deleted files
        valid = [it for it in self._items if Path(it.get("path", "")).exists()]
        if len(valid) != len(self._items):
            self._items = valid
            self._save()
        return list(self._items)
