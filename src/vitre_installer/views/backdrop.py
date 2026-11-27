# -*- coding: utf-8 -*-
"""
Full-screen wallpaper backdrop for pure Install Mode.

The standalone installer runs without vitre-shell, and the original design
delegated the background to ``swaybg``. On minimal install media (or a nested
WSL test session) ``swaybg`` is missing or fails to start, which left the
wizard sitting on a flat black screen. Painting the wallpaper in-process
removes that external dependency entirely.

The backdrop is a second top-level window in the installer process. Its title
is ``Vitre Desktop`` on purpose: arvit recognises that as the desktop surface,
pins it to the bottom of the window stack, and never gives it decorations or
focus — exactly the behaviour the shell's own wallpaper layer relies on.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.blur import SharedBlurProvider


class InstallerBackdrop(QWidget):
    """A full-screen wallpaper surface shown behind the installer wizard."""

    def __init__(self, wallpaper_path: Optional[str] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("installerBackdrop")

        # arvit treats this surface as the desktop: bottom of stack, no SSD,
        # no focus stealing.
        self.setWindowTitle("Vitre Desktop")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet("background: #0b0f19;")

        self._path = ""
        self._pixmap = QPixmap()
        self._scaled = QPixmap()
        self._scaled_size = QSize()

        self.set_wallpaper(wallpaper_path)

    def set_wallpaper(self, wallpaper_path: Optional[str] = None) -> None:
        path = wallpaper_path
        if not path:
            try:
                resolved = SharedBlurProvider.get_current_wallpaper_path()
                path = str(resolved) if resolved else ""
            except Exception:
                path = ""
        if path and Path(path).is_file():
            pm = QPixmap(path)
            if not pm.isNull():
                self._pixmap = pm
                self._path = path
        self._scaled = QPixmap()
        self._scaled_size = QSize()
        self.update()

    def _ensure_scaled(self) -> None:
        size = self.size()
        if size == self._scaled_size and not self._scaled.isNull():
            return
        self._scaled_size = size
        self._scaled = QPixmap()
        if self._pixmap.isNull() or size.width() <= 0 or size.height() <= 0:
            return
        # Same aspect-cover + center-crop mapping the shell wallpaper layer and
        # the SharedBlurProvider slices use, so the sharp backdrop aligns with
        # the blurred glass behind the wizard.
        scaled = self._pixmap.scaled(
            size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        if scaled.isNull():
            return
        crop_x = max(0, (scaled.width() - size.width()) // 2)
        crop_y = max(0, (scaled.height() - size.height()) // 2)
        self._scaled = scaled.copy(crop_x, crop_y, size.width(), size.height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        try:
            rect = self.rect()
            self._ensure_scaled()
            if not self._scaled.isNull():
                painter.drawPixmap(rect, self._scaled)
            else:
                # No wallpaper available: a dark slate gradient beats a hard
                # black void while still looking intentional.
                grad = QLinearGradient(0, 0, 0, rect.height())
                grad.setColorAt(0.0, QColor(16, 24, 39))
                grad.setColorAt(1.0, QColor(7, 10, 17))
                painter.fillRect(rect, grad)
        finally:
            painter.end()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._scaled = QPixmap()
        self._scaled_size = QSize()
