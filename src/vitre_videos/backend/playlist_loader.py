# -*- coding: utf-8 -*-
"""
Vitre Videos - Playlist Loader & Sibling Video Scanner
Scans directories for video files and maintains playlist navigation.
"""

import os
import re
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

SUPPORTED_VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".webm",
    ".flv", ".wmv", ".m4v", ".ts", ".ogv",
    ".3gp", ".mpg", ".mpeg"
}


def _natural_key(text: str):
    """Sort strings with embedded numbers naturally (e.g., episode 1, 2, 10)."""
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", text)]


class PlaylistLoader(QObject):
    """Manages video playlist discovered from directory or added manually."""

    playlist_changed = Signal(list)              # List of Path
    current_index_changed = Signal(int, Path)     # (index, Path)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._videos: List[Path] = []
        self._current_index: int = -1

    @property
    def videos(self) -> List[Path]:
        return list(self._videos)

    @property
    def current_index(self) -> int:
        return self._current_index

    @property
    def current_path(self) -> Optional[Path]:
        if 0 <= self._current_index < len(self._videos):
            return self._videos[self._current_index]
        return None

    @property
    def count(self) -> int:
        return len(self._videos)

    def load_path(self, target: Path):
        """Loads a file or directory. If file, scans its parent directory and sets index."""
        target = Path(target).resolve()
        if target.is_file():
            directory = target.parent
            self._scan_directory(directory)
            try:
                self._current_index = self._videos.index(target)
            except ValueError:
                self._videos.insert(0, target)
                self._current_index = 0
            if self.current_path:
                self.current_index_changed.emit(self._current_index, self.current_path)
        elif target.is_dir():
            self._scan_directory(target)
            if self._videos:
                self._current_index = 0
                self.current_index_changed.emit(0, self._videos[0])
            else:
                self._current_index = -1

    def _scan_directory(self, directory: Path):
        """Scans directory for supported video files and sorts naturally."""
        found: List[Path] = []
        if directory.exists() and directory.is_dir():
            try:
                for entry in directory.iterdir():
                    if entry.is_file() and entry.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS and not entry.name.startswith("."):
                        found.append(entry)
            except Exception:
                pass
        found.sort(key=lambda p: _natural_key(p.name))
        self._videos = found
        self.playlist_changed.emit(self._videos)

    def set_index(self, index: int) -> Optional[Path]:
        """Sets active video by index."""
        if 0 <= index < len(self._videos):
            self._current_index = index
            target = self._videos[index]
            self.current_index_changed.emit(index, target)
            return target
        return None

    def next_video(self, loop: bool = False) -> Optional[Path]:
        """Advances to next video in playlist."""
        if not self._videos:
            return None
        next_idx = self._current_index + 1
        if next_idx < len(self._videos):
            return self.set_index(next_idx)
        elif loop and len(self._videos) > 0:
            return self.set_index(0)
        return None

    def prev_video(self, loop: bool = False) -> Optional[Path]:
        """Goes to previous video in playlist."""
        if not self._videos:
            return None
        prev_idx = self._current_index - 1
        if prev_idx >= 0:
            return self.set_index(prev_idx)
        elif loop and len(self._videos) > 0:
            return self.set_index(len(self._videos) - 1)
        return None
