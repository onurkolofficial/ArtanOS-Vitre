# -*- coding: utf-8 -*-
"""
Vitre UI - VitreSurface (Base Acrylic Frosted Window)
Foundation class for frosted-glass windows and surface containers in ArtanOS.
Provides acrylic blur crop, noise grain, dynamic tint, and hairline borders.
"""

from typing import Optional
from PySide6.QtWidgets import QFrame
from PySide6.QtCore import Qt, QPoint, QRect, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush

from src.vitre_shell.core.blur import _generate_noise_pixmap
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme
from src.vitre_ui.core.element import VitreElementMixin


class VitreSurface(QFrame, VitreElementMixin):
    """
    Frosted-glass acrylic window base.
    Uses centralized theme.<NAME> and Colors engine for surface tint and border styling.
    Supports unique ID registration and querying via VitreSurface.getId("element_id").
    """

    def __init__(self, theme=None, radius: Optional[float] = None, parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._radius = radius
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def _effective_radius(self) -> float:
        if self._radius is not None:
            return float(self._radius)
        if self.theme and hasattr(self.theme, "radius_lg"):
            return float(self.theme.radius_lg)
        return 8.0

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        radius = self._effective_radius()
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
            # 1) Blurred wallpaper crop slice (desktop or SharedBlurProvider fallback)
            crop = None
            desktop = self.window()
            if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper:
                bw = desktop.blurred_wallpaper
                if not bw.isNull() and bw.width() > 0:
                    pos = self.mapTo(desktop, QPoint(0, 0))
                    crop = bw.copy(pos.x(), pos.y(), w_w, w_h)
            if crop is None or crop.isNull():
                try:
                    from src.vitre_shell.core.blur import SharedBlurProvider
                    gp = getattr(self, "_backdrop_origin", None)
                    if gp is None:
                        try:
                            gp = self.mapToGlobal(QPoint(0, 0))
                        except Exception:
                            gp = QPoint(0, 0)
                    global_geo = QRect(gp, self.size())
                    crop = SharedBlurProvider.get_slice(global_geo)
                except Exception:
                    crop = None

            if crop and not crop.isNull():
                painter.drawPixmap(0, 0, crop)

            # 2) Noise grain overlay (Acrylic / frosted glass depth)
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

        # 3) Tint (drawn using centralized Colors & theme)
        if self.theme:
            surf = getattr(self.theme, "surface" if blur_on else "surface_solid", theme.bg_surface)
            border = getattr(self.theme, "border", theme.border)
        else:
            surf = theme.bg_surface if blur_on else theme.bg_surface_solid
            border = theme.border

        painter.fillPath(path, QBrush(Colors.to_qcolor(surf)))

        # 4) Delicate hairline border
        painter.setClipping(False)
        painter.setPen(QPen(Colors.to_qcolor(border), 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w_w - 1, w_h - 1), radius, radius)
        painter.end()


__all__ = ["VitreSurface"]
