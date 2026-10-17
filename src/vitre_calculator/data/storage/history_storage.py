# -*- coding: utf-8 -*-
"""
Vitre Calculator - Data Storage: HistoryStorage
Atomic JSON persistence for calculation history items.
"""

import json
from pathlib import Path
from typing import List, Optional

from ..models.history_item import HistoryItem


class HistoryStorage:
    """Manages persistent reading and writing of calculation history to disk."""

    DEFAULT_PATH = Path.home() / ".config" / "artan" / "apps" / "vitre-calculator" / "history.json"
    MAX_ITEMS = 100

    def __init__(self, file_path: Optional[Path] = None):
        self.file_path = file_path or self.DEFAULT_PATH

    def load(self) -> List[HistoryItem]:
        """Loads and returns history entries from JSON storage."""
        if not self.file_path.is_file():
            return []
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [HistoryItem.from_dict(item) for item in data if isinstance(item, dict)]
        except Exception:
            pass
        return []

    def save(self, items: List[HistoryItem]):
        """Persists history entries to disk atomically."""
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            serializable = [item.to_dict() for item in items[-self.MAX_ITEMS:]]
            tmp_path = self.file_path.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(serializable, f, ensure_ascii=False, indent=2)
            tmp_path.replace(self.file_path)
        except Exception:
            pass

    def clear(self):
        """Removes the stored history file."""
        try:
            if self.file_path.is_file():
                self.file_path.unlink()
        except Exception:
            pass
