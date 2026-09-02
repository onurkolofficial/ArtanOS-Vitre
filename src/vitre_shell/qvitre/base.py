"""
Artan Linux QArtan Linux* Kit — Base Window
Tüm frosted-glass pencerelerin atası. Translucent + rounded + border.
Windows 11-style frosted glass: blurred wallpaper + noise grain + tint + border.
"""

from PySide6.QtWidgets import QFrame
from PySide6.QtCore import Qt, QPoint, QRectF, QEvent
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush

from src.vitre_shell.core.blur import _generate_noise_pixmap


def _rgba_to_qcolor(value: str, fallback: str = "#000000") -> QColor:
    if value is None:
        return QColor(fallback)
    s = str(value).strip()
    if s.startswith("rgba("):
        parts = s[5:-1].split(",")
        if len(parts) == 4:
            try:
                r = int(float(parts[0]))
                g = int(float(parts[1]))
                b = int(float(parts[2]))
                a = float(parts[3])
                if a > 1.0:
                    a = a / 255.0
                return QColor(r, g, b, int(max(0.0, min(1.0, a)) * 255 + 0.5))
            except (ValueError, TypeError):
                pass
    if s.startswith("rgb("):
        parts = s[4:-1].split(",")
        if len(parts) == 3:
            try:
                return QColor(int(float(parts[0])), int(float(parts[1])), int(float(parts[2])))
            except (ValueError, TypeError):
                pass
    c = QColor(s)
    return c if c.isValid() else QColor(fallback)


class QVitreWindow(QFrame):
    """Frosted-glass base. theme zorunlu değil, verilirse tint/border oradan alınır."""

    def __init__(self, theme=None, radius: float = None, parent=None):
        super().__init__(parent)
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
            from ..core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if blur_on:
            # 1) blurred crop slice (Desktop.blurred_wallpaper varsa)
            desktop = self.window()
            if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper:
                bw = desktop.blurred_wallpaper
                if not bw.isNull() and bw.width() > 0:
                    pos = self.mapTo(desktop, QPoint(0, 0))
                    crop = bw.copy(pos.x(), pos.y(), w_w, w_h)
                    painter.drawPixmap(0, 0, crop)

            # 2) noise grain overlay (Windows Acrylic style)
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

        # 3) tint (always drawn, solid when blur off)
        if blur_on:
            surf = getattr(self.theme, "surface", "rgba(18, 18, 18, 0.65)") if self.theme else "rgba(18, 18, 18, 0.65)"
        else:
            surf = getattr(self.theme, "surface_solid", "#141414") if self.theme else "#141414"
        border = getattr(self.theme, "border", "rgba(255, 255, 255, 0.12)") if self.theme else "rgba(255, 255, 255, 0.12)"
        painter.fillPath(path, QBrush(_rgba_to_qcolor(surf, "#121212")))

        # 4) border
        painter.setClipping(False)
        painter.setPen(QPen(_rgba_to_qcolor(border, "#ffffff"), 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w_w - 1, w_h - 1), radius, radius)
        painter.end()
