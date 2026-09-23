# -*- coding: utf-8 -*-
"""
Vitre Videos - Recent Videos Manager
Persists recently played videos to ~/.config/vitre/recent_videos.json.
"""

import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtCore import QObject, Signal


class RecentManager(QObject):
    """Manages history of recently opened videos."""

    recents_changed = Signal()

    _instance = None

    @classmethod
    def instance(cls) -> "RecentManager":
        if cls._instance is None:
            cls._instance = RecentManager()
        return cls._instance

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.config_dir = Path.home() / ".config" / "vitre"
        self.config_file = self.config_dir / "recent_videos.json"
        self._recents: List[Dict[str, Any]] = []
        self._load()

    def _load(self):
        if not self.config_file.exists():
            self._recents = []
            return
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                self._recents = json.load(f)
        except Exception:
            self._recents = []

    def _save(self):
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self._recents, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def add_recent(self, filepath: Path, position_ms: int = 0, duration_ms: int = 0):
        """Adds or bumps a video file to the top of recents."""
        p = Path(filepath).resolve()
        p_str = str(p)

        # Remove existing if present
        self._recents = [r for r in self._recents if r.get("path") != p_str]

        size_bytes = 0
        try:
            if p.exists():
                size_bytes = p.stat().st_size
        except Exception:
            pass

        item = {
            "path": p_str,
            "title": p.name,
            "last_opened": int(time.time()),
            "last_position_ms": int(position_ms),
            "duration_ms": int(duration_ms),
            "size_bytes": size_bytes
        }
        self._recents.insert(0, item)

        # Keep max 50 items
        self._recents = self._recents[:50]
        self._save()
        self.recents_changed.emit()

    def update_position(self, filepath: Path, position_ms: int, duration_ms: Optional[int] = None):
        """Updates last played position without bumping order."""
        p_str = str(Path(filepath).resolve())
        updated = False
        for r in self._recents:
            if r.get("path") == p_str:
                r["last_position_ms"] = int(position_ms)
                if duration_ms is not None and duration_ms > 0:
                    r["duration_ms"] = int(duration_ms)
                updated = True
                break
        if updated:
            self._save()

    def get_recents(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns filtered recents list, keeping only existing files."""
        valid = []
        changed = False
        for item in self._recents:
            p = Path(item.get("path", ""))
            if p.exists():
                valid.append(item)
            else:
                changed = True
        if changed:
            self._recents = valid
            self._save()
        return valid[:limit]

    def remove_recent(self, filepath: Path):
        """Removes a specific video from recents."""
        p_str = str(Path(filepath).resolve())
        orig_len = len(self._recents)
        self._recents = [r for r in self._recents if r.get("path") != p_str]
        if len(self._recents) != orig_len:
            self._save()
            self.recents_changed.emit()

    def clear_recents(self):
        """Clears all recent history."""
        self._recents = []
        self._save()
        self.recents_changed.emit()
