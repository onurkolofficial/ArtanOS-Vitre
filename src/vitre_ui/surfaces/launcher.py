# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLauncherSurface
Frosted acrylic container surface for the desktop application launcher.
Provides dynamic corner radii (panel vs fullscreen), hardware-accelerated frosted glass,
and integrated slide/fade animation management.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QFrame
from PySide6.QtCore import Qt, QPoint, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QBrush, QPen

from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_ui.core.theme import VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.colors import Colors


class VitreLauncherSurface(VitreSurface):
    """
    Frosted acrylic floating container for the application launcher.
    Automatically adjusts corner radius between panel mode (14px) and fullscreen (0px).
    """

    def __init__(self, *args, theme=None, radius: float = 14.0, parent: Optional[QWidget] = None, id: Optional[str] = "launcherContainer", **kwargs):
        launcher_arg = None
        if len(args) == 1:
            if hasattr(args[0], "text") or hasattr(args[0], "accent") or hasattr(args[0], "config"):
                theme = args[0]
            elif isinstance(args[0], QWidget):
                parent = args[0]
        elif len(args) >= 2:
            launcher_arg = args[0]
            theme = args[1]
            if len(args) >= 3 and isinstance(args[2], QWidget):
                parent = args[2]

        super().__init__(theme=theme, radius=radius, parent=parent, id=id, **kwargs)
        self.launcher = launcher_arg
        self.setObjectName("launcherContainer")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.animator = WidgetAnimator(self)
        self._is_fullscreen = False

    def set_fullscreen(self, fullscreen: bool):
        self._is_fullscreen = bool(fullscreen)
        self._radius = 0.0 if fullscreen else 14.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        radius = 0.0 if self._is_fullscreen else self._effective_radius()
        w_w, w_h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w_w, w_h), radius, radius)
        painter.setClipPath(path)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if blur_on:
            # 1) Blurred wallpaper crop slice (when running inside Vitre Desktop)
            desktop = self.window()
            if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper:
                bw = desktop.blurred_wallpaper
                if not bw.isNull() and bw.width() > 0:
                    pos = self.mapTo(desktop, QPoint(0, 0))
                    crop = bw.copy(pos.x(), pos.y(), w_w, w_h)
                    painter.drawPixmap(0, 0, crop)

            # 2) Noise grain overlay (Acrylic / frosted glass depth)
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                    nx = w_w // noise_pm.width() + 1
                    ny = w_h // noise_pm.height() + 1
                    for ix in range(nx):
                        for iy in range(ny):
                            painter.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

        # 3) Tint & Border: Standardized with SystemTrayFlyout, QuickSettingsFlyout, and VitreSurface
        theme = VitreTheme.current()
        if self.theme:
            surf = getattr(self.theme, "surface" if blur_on else "surface_solid", theme.bg_surface)
            border = getattr(self.theme, "border", theme.border)
        else:
            surf = theme.bg_surface if blur_on else theme.bg_surface_solid
            border = theme.border

        surf_color = Colors.to_qcolor(surf)
        border_color = Colors.to_qcolor(border)

        painter.fillPath(path, QBrush(surf_color))

        # 4) Hairline border for floating panel mode
        if not self._is_fullscreen:
            painter.setClipping(False)
            painter.setPen(QPen(border_color, 1.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(0.5, 0.5, w_w - 1, w_h - 1), radius, radius)

        painter.end()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = self.mapToGlobal(pos)
        parent = self.parentWidget()
        # Find launcher root if parented inside wrapper
        launcher = parent
        while launcher and launcher.__class__.__name__ != "Launcher":
            launcher = launcher.parentWidget() if hasattr(launcher, "parentWidget") else None

        if launcher and getattr(launcher, "_fullscreen", False):
            if hasattr(launcher, "_is_empty_space_click") and launcher._is_empty_space_click(gpos):
                launcher.animate_close()
                event.accept()
                return
        event.accept()

    def contextMenuEvent(self, event):
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()


__all__ = ["VitreLauncherSurface"]
