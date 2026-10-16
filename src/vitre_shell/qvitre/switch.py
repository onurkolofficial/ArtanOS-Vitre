"""
Vitre Desktop Environment - QVitreSwitch (Modern Animated Frosted Toggle Switch)
Features:
  - Pill-shaped frosted glass track with smooth animated sliding thumb
  - Smooth QPropertyAnimation on toggle
  - Label text support with clickable hit testing
  - Full theme reactivity (accent fill when active, frosted when inactive)
  - 100% compatible drop-in subclass of QAbstractButton
"""

from typing import Optional, Union
from PySide6.QtWidgets import QAbstractButton, QWidget
from PySide6.QtCore import (
    Qt, QRectF, QPointF, QSize, Property, QPropertyAnimation, QEasingCurve, Signal
)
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


class QVitreSwitch(QAbstractButton):
    """
    Modern iOS/Windows 11-style animated toggle switch.
    """

    def __init__(self, text: str = "", checked: bool = False, parent: Optional[QWidget] = None, theme=None):
        super().__init__(parent)
        self.setText(text)
        self.theme = theme
        self.setCheckable(True)

        self._track_w = 42.0
        self._track_h = 24.0
        self._thumb_size = 18.0
        self._padding = 3.0

        # Thumb position property for smooth animation
        self._thumb_pos = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        self.setChecked(checked)

        self._animation = QPropertyAnimation(self, b"thumb_position", self)
        self._animation.setDuration(160)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.toggled.connect(self._on_toggled)

        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        font = self.font()
        font.setPointSize(12)
        self.setFont(font)

    # --- Property Animation ---

    def get_thumb_pos(self) -> float:
        return self._thumb_pos

    def set_thumb_pos(self, val: float):
        self._thumb_pos = float(val)
        self.update()

    thumb_position = Property(float, get_thumb_pos, set_thumb_pos)

    def _on_toggled(self, checked: bool):
        start = self._thumb_pos
        end = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        self._animation.stop()
        self._animation.setStartValue(start)
        self._animation.setEndValue(end)
        self._animation.start()

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        self._thumb_pos = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        self.update()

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

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        w = int(self._track_w + (10 + text_w if self.text() else 0))
        h = max(26, fm.height() + 4)
        return QSize(w, h)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        h = float(self.height())
        is_dark = self._is_dark()
        accent = self._get_accent()
        is_enabled = self.isEnabled()
        checked = self.isChecked()

        # 1. Track Geometry
        track_y = (h - self._track_h) / 2.0
        track_rect = QRectF(1.0, track_y, self._track_w, self._track_h)
        track_radius = self._track_h / 2.0

        accent_q = _parse_rgba(accent, "#3b82f6")

        # 2. Colors
        if not is_enabled:
            track_bg = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 12)
            track_border = QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 18)
            thumb_color = QColor(255, 255, 255, 80) if is_dark else QColor(0, 0, 0, 80)
            text_color = QColor(255, 255, 255, 75) if is_dark else QColor(0, 0, 0, 75)
        elif checked:
            track_bg = accent_q
            track_border = QColor(255, 255, 255, 45)
            thumb_color = QColor("#ffffff")
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")
        else:
            track_bg = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 18)
            track_border = QColor(255, 255, 255, 35) if is_dark else QColor(0, 0, 0, 25)
            thumb_color = QColor("#ffffff")
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")

        # 3. Draw Track
        track_path = QPainterPath()
        track_path.addRoundedRect(track_rect, track_radius, track_radius)
        painter.fillPath(track_path, QBrush(track_bg))

        # Focus ring or track border
        if self.hasFocus() and is_enabled:
            painter.setPen(QPen(accent_q, 1.8))
            painter.drawPath(track_path)
        else:
            painter.setPen(QPen(track_border, 1.0))
            painter.drawPath(track_path)

        # 4. Draw Thumb Circle with subtle drop shadow
        thumb_y = track_y + (self._track_h - self._thumb_size) / 2.0
        thumb_x = track_rect.x() + self._thumb_pos
        thumb_rect = QRectF(thumb_x, thumb_y, self._thumb_size, self._thumb_size)

        # Shadow
        shadow_rect = QRectF(thumb_x, thumb_y + 1.0, self._thumb_size, self._thumb_size)
        painter.setBrush(QBrush(QColor(0, 0, 0, 45)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(shadow_rect)

        # Thumb
        painter.setBrush(QBrush(thumb_color))
        painter.drawEllipse(thumb_rect)

        # 5. Draw Label Text
        if self.text():
            painter.setFont(self.font())
            painter.setPen(text_color)
            fm = QFontMetrics(self.font())
            text_x = self._track_w + 10.0
            text_y = (h - fm.height()) / 2.0
            text_rect = QRectF(text_x, text_y, float(self.width()) - text_x, float(fm.height()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


# Alias
VitreSwitch = QVitreSwitch
VitreToggle = QVitreSwitch
