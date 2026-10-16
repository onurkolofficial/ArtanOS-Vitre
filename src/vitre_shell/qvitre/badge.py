"""
Vitre Desktop Environment - QVitreBadge (Frosted Pill / Status Tag)
Features:
  - Frosted pill badge for statuses, tags, categories, and count indicators
  - Variants: 'primary', 'secondary', 'success', 'warning', 'danger'
  - Optional leading status dot
  - Drop-in QLabel subclass
"""

from typing import Optional, Union
from PySide6.QtWidgets import QLabel, QWidget
from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics


class QVitreBadge(QLabel):
    """
    Frosted glass pill badge.
    """

    def __init__(self, text: str = "", variant: str = "secondary", dot: bool = False, parent: Optional[QWidget] = None, theme=None):
        super().__init__(text, parent)
        self.theme = theme
        self._variant = variant.lower()
        self._show_dot = bool(dot)

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = self.font()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        self.setFixedHeight(22)

    def set_variant(self, variant: str):
        self._variant = str(variant).lower()
        self.update()

    def set_dot(self, show: bool):
        self._show_dot = bool(show)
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

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        w = text_w + 16 + (10 if self._show_dot else 0)
        return QSize(max(24, w), 22)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = h / 2.0
        is_dark = self._is_dark()
        var = self._variant

        # Resolve Colors based on variant
        if var == "primary":
            bg = QColor(59, 130, 246, 35)
            border = QColor(59, 130, 246, 80)
            text_color = QColor("#60a5fa") if is_dark else QColor("#2563eb")
            dot_color = QColor("#3b82f6")
        elif var == "success":
            bg = QColor(16, 185, 129, 35)
            border = QColor(16, 185, 129, 80)
            text_color = QColor("#34d399") if is_dark else QColor("#059669")
            dot_color = QColor("#10b981")
        elif var == "warning":
            bg = QColor(245, 158, 11, 35)
            border = QColor(245, 158, 11, 80)
            text_color = QColor("#fbbf24") if is_dark else QColor("#d97706")
            dot_color = QColor("#f59e0b")
        elif var == "danger":
            bg = QColor(239, 68, 68, 35)
            border = QColor(239, 68, 68, 80)
            text_color = QColor("#f87171") if is_dark else QColor("#dc2626")
            dot_color = QColor("#ef4444")
        else:  # secondary
            bg = QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 12)
            border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 18)
            text_color = QColor("#ffffff") if is_dark else QColor("#18181b")
            dot_color = QColor("#a1a1aa")

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        # Draw content
        painter.setFont(self.font())
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        text_h = fm.height()

        content_w = text_w + (10 if self._show_dot else 0)
        start_x = (w - content_w) / 2.0

        if self._show_dot:
            dot_y = h / 2.0
            painter.setBrush(QBrush(dot_color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(start_x + 3.0, dot_y), 3.0, 3.0)
            start_x += 10.0

        if self.text():
            painter.setPen(text_color)
            text_y = (h - text_h) / 2.0
            painter.drawText(QRectF(start_x, text_y, text_w + 2, text_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


# Alias
VitreBadge = QVitreBadge
