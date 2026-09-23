# -*- coding: utf-8 -*-
"""
Gallery Loader & Sibling Image Scanner
Scans directories for image files and generates cached thumbnails asynchronously.
"""

import os
from pathlib import Path
from typing import List, Optional, Dict
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool, Qt, QSize
from PySide6.QtGui import QImage, QPixmap, QImageReader

SUPPORTED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp",
    ".gif", ".svg", ".ico", ".tiff", ".tif", ".jfif"
}


class ThumbnailWorker(QRunnable):
    def __init__(self, filepath: Path, target_size: QSize, callback):
        super().__init__()
        self.filepath = filepath
        self.target_size = target_size
        self.callback = callback

    def run(self):
        try:
            reader = QImageReader(str(self.filepath))
            orig_size = reader.size()
            if orig_size.isValid() and (orig_size.width() > self.target_size.width() * 2 or orig_size.height() > self.target_size.height() * 2):
                reader.setScaledSize(self.target_size.scaled(self.target_size, Qt.KeepAspectRatio))
            img = reader.read()
            if not img.isNull():
                thumb = img.scaled(
                    self.target_size,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.callback(self.filepath, thumb)
        except Exception:
            pass


class GalleryLoader(QObject):
    images_changed = Signal(list)  # List[Path]
    current_index_changed = Signal(int, Path)
    thumbnail_ready = Signal(Path, QPixmap)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._images: List[Path] = []
        self._current_index: int = -1
        self._current_dir: Optional[Path] = None
        self._thumbnail_cache: Dict[Path, QPixmap] = {}
        self._pool = QThreadPool.globalInstance()

    @property
    def images(self) -> List[Path]:
        return self._images

    @property
    def current_index(self) -> int:
        return self._current_index

    @property
    def current_path(self) -> Optional[Path]:
        if 0 <= self._current_index < len(self._images):
            return self._images[self._current_index]
        return None

    @property
    def count(self) -> int:
        return len(self._images)

    def load_path(self, target_path: Path):
        """Loads an image file and scans its parent directory for siblings."""
        p = Path(target_path).resolve()
        if not p.exists():
            return

        target_dir = p if p.is_dir() else p.parent
        self._current_dir = target_dir

        self.rescan(target_file=p if p.is_file() else None)

    def rescan(self, target_file: Optional[Path] = None):
        """Scans current directory and updates file list."""
        if not self._current_dir or not self._current_dir.exists():
            return

        found = []
        try:
            for entry in self._current_dir.iterdir():
                if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS:
                    found.append(entry)
        except Exception:
            pass

        # Sort natural case-insensitive
        found.sort(key=lambda x: x.name.lower())
        self._images = found
        self.images_changed.emit(self._images)

        # Set index
        if target_file and target_file in self._images:
            self._current_index = self._images.index(target_file)
        elif self._images:
            self._current_index = 0
        else:
            self._current_index = -1

        if self.current_path:
            self.current_index_changed.emit(self._current_index, self.current_path)

    def set_index(self, index: int) -> bool:
        if 0 <= index < len(self._images):
            if index != self._current_index:
                self._current_index = index
                self.current_index_changed.emit(self._current_index, self.current_path)
                return True
        return False

    def next_image(self) -> bool:
        if not self._images:
            return False
        next_idx = (self._current_index + 1) % len(self._images)
        return self.set_index(next_idx)

    def prev_image(self) -> bool:
        if not self._images:
            return False
        prev_idx = (self._current_index - 1) % len(self._images)
        return self.set_index(prev_idx)

    def request_thumbnail(self, filepath: Path, size: QSize = QSize(96, 72)):
        """Returns cached thumbnail or enqueues background worker."""
        if filepath in self._thumbnail_cache:
            return self._thumbnail_cache[filepath]

        def _on_done(p: Path, qimg: QImage):
            pm = QPixmap.fromImage(qimg)
            self._thumbnail_cache[p] = pm
            self.thumbnail_ready.emit(p, pm)

        worker = ThumbnailWorker(filepath, size, _on_done)
        self._pool.start(worker)
        return None
