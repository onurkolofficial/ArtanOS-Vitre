# -*- coding: utf-8 -*-
"""
Vitre Photos - PhotosService
Orchestrates image engine, gallery loader, GIF player, and recent manager.
Provides a clean API surface for the UI layer, following the Vitre service
layer pattern used by other ArtanOS applications (e.g. vitre-files).
"""

from pathlib import Path
from typing import Optional, List, Callable
from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from .image_engine import ImageEngine, MarkupItem
from .gallery_loader import GalleryLoader, SUPPORTED_EXTENSIONS
from .gif_player import GifPlayer
from .recent_manager import RecentManager


class PhotosService(QObject):
    """
    Central service for Vitre Photos business logic.

    Signals:
        image_changed (QPixmap)        A new static image was loaded.
        gif_frame_ready (QPixmap)      A new GIF frame is ready.
        playback_state_changed (bool)  GIF playback toggled.
        gif_frame_index_changed (int)  Current GIF frame index.
        history_changed (bool)         Undo/redo state changed.
        zoom_changed (float)           Canvas zoom level changed.
        current_index_changed (int, Path) Gallery index + filepath changed.
        title_changed (str, str)       Window title should update.
        slideshow_toggled (bool)       Slideshow started/stopped.
    """

    image_changed = Signal(object)
    gif_frame_ready = Signal(object)
    playback_state_changed = Signal(bool)
    gif_frame_index_changed = Signal(int)
    history_changed = Signal(bool)
    zoom_changed = Signal(float)
    current_index_changed = Signal(int, object)  # (index, Path)
    title_changed = Signal(str, str)
    slideshow_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)

        # Engines
        self.engine = ImageEngine(self)
        self.loader = GalleryLoader(self)
        self.gif_player = GifPlayer(self)
        self.recent_manager = RecentManager.instance()

        # Slideshow timer
        self._slideshow_timer = None
        self._is_slideshow = False

        # Cross-wire engine <-> loader signals
        self.loader.current_index_changed.connect(self._on_loader_index_changed)
        self.gif_player.frame_ready.connect(self.gif_frame_ready.emit)
        self.gif_player.playback_state_changed.connect(self.playback_state_changed.emit)
        self.gif_player.frame_index_changed.connect(self.gif_frame_index_changed.emit)
        self.engine.history_changed.connect(self.history_changed.emit)
        # Engine -> Service: propagate image changes (rotate, flip, straighten, etc.)
        self.engine.image_changed.connect(self.image_changed.emit)

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def open_path(self, path: Path):
        """Open a file or directory. Emits title_changed."""
        p = Path(path).resolve()
        if not p.exists():
            return

        if p.is_dir():
            self.loader.load_path(p)
            self._emit_title(_("Photos"), "")
            return

        is_gif = p.suffix.lower() == ".gif"
        if is_gif and self.gif_player.load(p):
            self.loader.load_path(p)
            self.title_changed.emit(_("Photos"), p.name)
            self.recent_manager.add_recent(p)
            return

        # Static image
        self.gif_player.stop()
        self.loader.load_path(p)
        self.title_changed.emit(_("Photos"), p.name)
        self.recent_manager.add_recent(p)

    def next_image(self):
        self.loader.next_image()

    def prev_image(self):
        self.loader.prev_image()

    # ------------------------------------------------------------------
    # Transformations
    # ------------------------------------------------------------------
    def rotate_90(self, clockwise: bool = True):
        self.engine.rotate_90(clockwise=clockwise)

    def flip(self, horizontal: bool = True):
        self.engine.flip(horizontal=horizontal)

    def undo(self):
        self.engine.undo()

    def redo(self):
        self.engine.redo()

    # ------------------------------------------------------------------
    # Slideshow
    # ------------------------------------------------------------------
    def start_slideshow(self):
        if not self._is_slideshow:
            self._is_slideshow = True
            self._start_timer()
            self.slideshow_toggled.emit(True)

    def stop_slideshow(self):
        if self._is_slideshow:
            self._is_slideshow = False
            self._stop_timer()
            self.slideshow_toggled.emit(False)

    def toggle_slideshow(self):
        if self._is_slideshow:
            self.stop_slideshow()
        else:
            self.start_slideshow()

    def _start_timer(self):
        from PySide6.QtCore import QTimer
        self._slideshow_timer = QTimer(self)
        self._slideshow_timer.setInterval(3000)
        self._slideshow_timer.timeout.connect(self.next_image)
        self._slideshow_timer.start()

    def _stop_timer(self):
        if self._slideshow_timer:
            self._slideshow_timer.stop()
            self._slideshow_timer.deleteLater()
            self._slideshow_timer = None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    def _on_loader_index_changed(self, index: int, filepath: Path):
        self.current_index_changed.emit(index, filepath)
        self.title_changed.emit(_("Photos"), filepath.name)

        is_gif = filepath.suffix.lower() == ".gif"
        if is_gif and self.gif_player.load(filepath):
            self.recent_manager.add_recent(filepath)
            return

        self.gif_player.stop()
        success = self.engine.load_file(filepath)
        if success:
            self.image_changed.emit(self.engine.display_pixmap)
            self.recent_manager.add_recent(
                filepath, self.engine.width, self.engine.height
            )

    @property
    def current_path(self) -> Optional[Path]:
        return self.loader.current_path

    @property
    def is_slideshow_active(self) -> bool:
        return self._is_slideshow

    @property
    def has_image(self) -> bool:
        return self.engine.has_image

    @property
    def display_pixmap(self):
        return self.engine.display_pixmap

    @property
    def width(self) -> int:
        return self.engine.width

    @property
    def height(self) -> int:
        return self.engine.height


__all__ = ["PhotosService"]
