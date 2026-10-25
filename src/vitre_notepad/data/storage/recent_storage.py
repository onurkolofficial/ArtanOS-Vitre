# -*- coding: utf-8 -*-
"""
Vitre Notepad - Recent Files Storage
Manages the history of recently opened documents and persists them to JSON.
"""

import json
from pathlib import Path
from typing import List, Optional
from PySide6.QtCore import QObject, Signal
from src.vitre_notepad.core.constants import MAX_RECENT_FILES


class RecentStorage(QObject):
    """Manages persistence and retrieval of recent documents for Vitre Notepad."""
    recent_changed = Signal()
    _instance: Optional["RecentStorage"] = None

    def __init__(self, parent=None, config_dir: Optional[Path] = None):
        super().__init__(parent)
        self._config_dir = config_dir or (Path.home() / ".config" / "artan")
        self._history_file = self._config_dir / "recent_notepad.json"
        self._recent_files: List[Path] = []
        self._load()

    @classmethod
    def instance(cls) -> "RecentStorage":
        if cls._instance is None:
            cls._instance = RecentStorage()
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
                json.dump([str(p.resolve()) for p in self._recent_files[:MAX_RECENT_FILES]], f, indent=2)
        except Exception:
            pass

    def add_file(self, path: Path):
        """Adds a file to recent list or moves it to the front."""
        try:
            resolved = Path(path).resolve()
            if resolved in self._recent_files:
                self._recent_files.remove(resolved)
            self._recent_files.insert(0, resolved)
            self._recent_files = self._recent_files[:MAX_RECENT_FILES]
            self._save()
            self.recent_changed.emit()
        except Exception:
            pass

    def remove_file(self, path: Path):
        """Removes a file from recent list."""
        try:
            resolved = Path(path).resolve()
            if resolved in self._recent_files:
                self._recent_files.remove(resolved)
                self._save()
                self.recent_changed.emit()
        except Exception:
            pass

    def get_recent_files(self) -> List[Path]:
        """Returns valid existing recent files."""
        return [p for p in self._recent_files if p.exists() and p.is_file()]

    def clear(self):
        """Clears all recent files history."""
        self._recent_files.clear()
        self._save()
        self.recent_changed.emit()
