"""
Vitre Desktop Environment - QVitreRadioButton (Modern Frosted Glass Radio Button)
Features:
  - Custom vector circular indicator matching Windows 11 / macOS design
  - Accent colored inner bullet when selected with smooth rendering
  - Frosted translucent border and background when unselected
  - Focus ring for keyboard accessibility
  - 100% drop-in subclass of QRadioButton
"""

from typing import Optional, Union
from PySide6.QtWidgets import QRadioButton, QWidget
from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics, QCursor
)


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    if isinstance(val, QColor):
        return val
    if not val:
        return QColor(fallback)
    s = str(val).strip()
    if s.startswith("rgba"):
        try:
            parts = s.replace("rgba(", "").replace(")", "").split(",")
            r = int(float(parts[0].strip()))
            g = int(float(parts[1].strip()))
            b = int(float(parts[2].strip()))
            a_raw = float(parts[3].strip())
            a = int(a_raw * 255 if a_raw <= 1.0 else a_raw)
            return QColor(r, g, b, max(0, min(255, a)))
        except Exception:
            return QColor(fallback)
    c = QColor(s)
    return c if c.isValid() else QColor(fallback)


class QVitreRadioButton(QRadioButton):
    """
    Modern frosted glass radio button.
    """

    def __init__(self, text: str = "", parent: Optional[QWidget] = None, theme=None):
        super().__init__(text, parent)
        self.theme = theme
        self._hovered = False
        self._pressed = False

        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        font = self.font()
        font.setPointSize(12)
        self.setFont(font)

    def _get_theme(self):
        if self.theme:
            return self.theme
        win = self.window()
        if win and hasattr(win, "theme") and win.theme:
            return win.theme
        try:
            from src.vitre_shell.core.config import config
            from src.vitre_shell.theme import Theme
            return Theme(config)
        except Exception:
            return None

    def _is_dark(self) -> bool:
        t = self._get_theme()
        if t and hasattr(t, "is_dark"):
            return bool(t.is_dark)
        if t and hasattr(t, "mode"):
            return t.mode == "dark"
        return True

    def _get_accent(self) -> str:
        t = self._get_theme()
        if t and hasattr(t, "accent"):
            return str(t.accent)
        return "#3b82f6"

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        w = 18 + (8 + text_w if self.text() else 0) + 4
        h = max(24, fm.height() + 4)
        return QSize(w, h)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        h = float(self.height())
        is_dark = self._is_dark()
        accent = self._get_accent()
        is_enabled = self.isEnabled()
        checked = self.isChecked()

        # 1. Circle Geometry
        circle_size = 18.0
        cy = (h - circle_size) / 2.0
        circle_rect = QRectF(1.0, cy, circle_size, circle_size)
        center = QPointF(circle_rect.x() + circle_size / 2.0, circle_rect.y() + circle_size / 2.0)

        # 2. Colors
        accent_q = _parse_rgba(accent, "#3b82f6")
        if not is_enabled:
            bg_color = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border_color = QColor(255, 255, 255, 15) if is_dark else QColor(0, 0, 0, 15)
            text_color = QColor(255, 255, 255, 80) if is_dark else QColor(0, 0, 0, 80)
        elif checked:
            bg_color = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 14)
            border_color = accent_q
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")
        else:
            if self._pressed:
                bg_color = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)
                border_color = QColor(255, 255, 255, 60) if is_dark else QColor(0, 0, 0, 45)
            elif self._hovered:
                bg_color = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 14)
                border_color = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 30)
            else:
                bg_color = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 8)
                border_color = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")

        # 3. Draw Outer Circle
        painter.setBrush(QBrush(bg_color))
        if self.hasFocus() and is_enabled:
            painter.setPen(QPen(accent_q, 1.8))
        else:
            painter.setPen(QPen(border_color, 1.5 if checked else 1.0))
        painter.drawEllipse(circle_rect)

        # 4. Draw Inner Bullet if checked
        if checked:
            bullet_radius = 4.5
            painter.setBrush(QBrush(accent_q if is_enabled else QColor(255, 255, 255, 60)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, bullet_radius, bullet_radius)

        # 5. Draw Label Text
        if self.text():
            painter.setFont(self.font())
            painter.setPen(text_color)
            fm = QFontMetrics(self.font())
            text_x = circle_size + 10.0
            text_y = (h - fm.height()) / 2.0
            text_rect = QRectF(text_x, text_y, float(self.width()) - text_x, float(fm.height()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


# Alias
VitreRadioButton = QVitreRadioButton
