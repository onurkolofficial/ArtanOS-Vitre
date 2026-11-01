# -*- coding: utf-8 -*-
"""
Vitre Files - Bookmarks Persistence Storage
Atomic JSON persistence for user pinned folders / sidebar locations.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import List, Optional

from src.vitre_files.data.models.bookmark import BookmarkItem


class BookmarksStorage:
    """Atomic storage for custom bookmarks and pinned places."""

    def __init__(self, file_path: Optional[Path] = None):
        if file_path is not None:
            self.file_path = Path(file_path).resolve()
        else:
            base = Path(os.path.expanduser("~/.config/artan/apps/vitre-files"))
            base.mkdir(parents=True, exist_ok=True)
            self.file_path = base / "bookmarks.json"

    def load(self) -> List[BookmarkItem]:
        """Loads bookmarks from storage file."""
        if not self.file_path.exists():
            return []
        try:
            raw = self.file_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, list):
                return [BookmarkItem.from_dict(d) for d in data if isinstance(d, dict)]
        except Exception:
            pass
        return []

    def save(self, items: List[BookmarkItem]):
        """Persists bookmarks atomically to file."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        data = [it.to_dict() for it in items]
        raw = json.dumps(data, indent=2, ensure_ascii=False)

        # Atomic write
        temp_fd, temp_path = tempfile.mkstemp(
            dir=str(self.file_path.parent),
            prefix="bookmarks_",
            suffix=".tmp"
        )
        try:
            with open(temp_fd, "w", encoding="utf-8") as f:
                f.write(raw)
            # On Windows atomic replace
            if os.path.exists(self.file_path):
                os.replace(temp_path, self.file_path)
            else:
                os.rename(temp_path, self.file_path)
        except Exception:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise

    def clear(self):
        """Clears bookmarks file."""
        if self.file_path.exists():
            try:
                self.file_path.unlink()
            except Exception:
                pass


bookmarks_storage = BookmarksStorage()

__all__ = ["BookmarksStorage", "bookmarks_storage"]

