"""
Vitre Desktop Environment - QVitreCheckbox (Modern Frosted Glass CheckBox)
Features:
  - Custom vector checkmark indicator with clean rounded corners
  - Accent color fill when checked with crisp vector checkmark
  - Frosted translucent border and background when unchecked
  - Focus ring for keyboard accessibility
  - 100% drop-in subclass of QCheckBox
"""

from typing import Optional, Union
from PySide6.QtWidgets import QCheckBox, QWidget, QStyle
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


class QVitreCheckbox(QCheckBox):
    """
    Modern frosted glass checkbox with vector checkmark and theme integration.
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
        check_state = self.checkState()

        # 1. Box Geometry
        box_size = 18.0
        box_y = (h - box_size) / 2.0
        box_rect = QRectF(1.0, box_y, box_size, box_size)
        radius = 4.5

        # 2. Colors
        accent_q = _parse_rgba(accent, "#3b82f6")
        if not is_enabled:
            box_bg = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            box_border = QColor(255, 255, 255, 15) if is_dark else QColor(0, 0, 0, 15)
            text_color = QColor(255, 255, 255, 80) if is_dark else QColor(0, 0, 0, 80)
        elif check_state != Qt.CheckState.Unchecked:
            box_bg = accent_q.darker(110) if self._pressed else (accent_q.lighter(115) if self._hovered else accent_q)
            box_border = QColor(255, 255, 255, 60)
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")
        else:
            if self._pressed:
                box_bg = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)
                box_border = QColor(255, 255, 255, 60) if is_dark else QColor(0, 0, 0, 45)
            elif self._hovered:
                box_bg = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 14)
                box_border = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 30)
            else:
                box_bg = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 8)
                box_border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")

        # 3. Draw Box
        path = QPainterPath()
        path.addRoundedRect(box_rect, radius, radius)
        painter.fillPath(path, QBrush(box_bg))

        # Focus ring or normal border
        if self.hasFocus() and is_enabled:
            painter.setPen(QPen(accent_q, 1.8))
            painter.drawPath(path)
        else:
            painter.setPen(QPen(box_border, 1.0))
            painter.drawPath(path)

        # 4. Draw Vector Checkmark or Dash
        if check_state == Qt.CheckState.Checked:
            # Crisp vector tick
            pen = QPen(QColor("#ffffff"), 2.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)

            bx = box_rect.x()
            by = box_rect.y()
            # Points for checkmark inside 18x18
            p1 = QPointF(bx + 4.5, by + 9.5)
            p2 = QPointF(bx + 7.5, by + 13.0)
            p3 = QPointF(bx + 13.5, by + 5.5)

            tick_path = QPainterPath()
            tick_path.moveTo(p1)
            tick_path.lineTo(p2)
            tick_path.lineTo(p3)
            painter.drawPath(tick_path)

        elif check_state == Qt.CheckState.PartiallyChecked:
            # Horizontal minus bar
            pen = QPen(QColor("#ffffff"), 2.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            bx = box_rect.x()
            by = box_rect.y()
            painter.drawLine(QPointF(bx + 5.0, by + 9.0), QPointF(bx + 13.0, by + 9.0))

        # 5. Draw Label Text
        if self.text():
            painter.setFont(self.font())
            painter.setPen(text_color)
            fm = QFontMetrics(self.font())
            text_x = box_size + 10.0
            text_y = (h - fm.height()) / 2.0
            text_rect = QRectF(text_x, text_y, float(self.width()) - text_x, float(fm.height()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


# Alias
VitreCheckbox = QVitreCheckbox
