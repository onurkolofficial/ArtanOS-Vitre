# -*- coding: utf-8 -*-
"""
Vitre Notepad - Recent Files Manager
Tracks recently opened documents and persists them cleanly.
"""

import json
from pathlib import Path
from typing import List, Optional
from PySide6.QtCore import QObject, Signal


class RecentManager(QObject):
    """Manages the history of recent files for Vitre Notepad."""
    recent_changed = Signal()
    _instance: Optional["RecentManager"] = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._config_dir = Path.home() / ".config" / "artan"
        self._history_file = self._config_dir / "recent_notepad.json"
        self._recent_files: List[Path] = []
        self._load()

    @classmethod
    def instance(cls) -> "RecentManager":
        if cls._instance is None:
            cls._instance = RecentManager()
        return cls._instance

    def _load(self):
        self._recent_files.clear()
        if not self._history_file.exists():
            return
        try:
            with open(self._history_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for p_str in data:
                        p = Path(p_str)
                        if p.exists() and p.is_file() and p not in self._recent_files:
                            self._recent_files.append(p)
        except Exception:
            self._recent_files = []

    def _save(self):
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            with open(self._history_file, "w", encoding="utf-8") as f:
                json.dump([str(p.resolve()) for p in self._recent_files[:20]], f, indent=2)
        except Exception:
            pass

    def add_file(self, path: Path):
        """Adds a file to recent list or moves it to the top."""
        try:
            resolved = path.resolve()
            if resolved in self._recent_files:
                self._recent_files.remove(resolved)
            self._recent_files.insert(0, resolved)
            self._recent_files = self._recent_files[:20]
            self._save()
            self.recent_changed.emit()
        except Exception:
            pass

    def get_recent_files(self) -> List[Path]:
        """Returns valid recent files."""
        # Filter existing only
        valid = [p for p in self._recent_files if p.exists() and p.is_file()]
        if len(valid) != len(self._recent_files):
            self._recent_files = valid
            self._save()
        return list(self._recent_files)

    def clear(self):
        """Clears recent files history."""
        self._recent_files.clear()
        self._save()
        self.recent_changed.emit()
