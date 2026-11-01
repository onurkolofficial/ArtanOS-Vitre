"""
Wallpaper Layer for Vitre Desktop Environment.
"""
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QSize, Signal, QPoint
from PySide6.QtGui import QPixmap, QPainter, QColor, QContextMenuEvent

from src.vitre_ui import VitreLabel
from src.vitre_shell.core.config import config
from src.vitre_shell.components.common import _rgba_to_qcolor

class WallpaperLayer(VitreLabel):
    def __init__(self, theme, parent=None):
        super().__init__("", parent=parent)
        self.theme = theme
        self._path = ""
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background: #000000;")

    def set_wallpaper(self, path: str):
        if not path:
            return
        resolved = str(path)
        if not Path(resolved).exists():
            try:
                from src.vitre_shell.services.wallpaper_service import wallpaper_service
                for w in wallpaper_service.wallpapers:
                    if w["name"] == resolved or w["path"] == resolved:
                        resolved = w["path"]
                        break
            except Exception:
                pass
        self._path = resolved
        self._rescale()

    def _rescale(self):
        if not self._path:
            return
        try:
            pm = QPixmap(self._path)
            if pm.isNull():
                return
            self._pixmap = pm
            w = max(self.width(), 320)
            h = max(self.height(), 240)
            scaled = pm.scaled(
                QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            # Center-crop to exact widget dimensions to prevent oversized
            # pixmaps that VirtualBox's limited graphics driver may fail to render
            if scaled.width() > w or scaled.height() > h:
                crop_x = max(0, (scaled.width() - w) // 2)
                crop_y = max(0, (scaled.height() - h) // 2)
                scaled = scaled.copy(crop_x, crop_y, w, h)
            self.setPixmap(scaled)
        except Exception:
            pass

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def mousePressEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        desktop = self.window()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        if desktop and hasattr(desktop, "show_desktop_context_menu"):
            desktop.show_desktop_context_menu(gpos)
        else:
            super().contextMenuEvent(event)

