"""
Vitre Desktop Environment - QVitreCard (Frosted Glass Container Card)
Features:
  - Frosted translucent card container matching Windows 11 / macOS glass cards
  - Delicate hairline glass border and rounded corners (12px default)
  - Optional hoverable / clickable mode with clicked signal
  - Drop-in QFrame subclass
"""

from typing import Optional, Union
from PySide6.QtWidgets import QFrame, QWidget
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QCursor


class QVitreCard(QFrame):
    """
    Frosted acrylic container card for grouping controls, list items, and settings sections.
    """

    clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None, hoverable: bool = False, theme=None, radius: float = 12.0):
        super().__init__(parent)
        self.theme = theme
        self._hoverable = hoverable
        self._hovered = False
        self._pressed = False
        self._radius = float(radius)

        if hoverable:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

    def set_hoverable(self, val: bool):
        self._hoverable = bool(val)
        self.setCursor(QCursor(Qt.PointingHandCursor if val else Qt.ArrowCursor))
        self.setMouseTracking(bool(val))
        self.update()

    def set_radius(self, val: float):
        self._radius = float(val)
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

    def enterEvent(self, event):
        if self._hoverable:
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._hoverable:
            self._hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self._hoverable and event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._hoverable and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        is_dark = self._is_dark()

        if self._hoverable:
            if self._pressed:
                bg = QColor(255, 255, 255, 26) if is_dark else QColor(0, 0, 0, 20)
                border = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 35)
            elif self._hovered:
                bg = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 14)
                border = QColor(255, 255, 255, 35) if is_dark else QColor(0, 0, 0, 25)
            else:
                bg = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 8)
                border = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 15)
        else:
            bg = QColor(255, 255, 255, 10) if is_dark else QColor(0, 0, 0, 6)
            border = QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 12)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)


# Alias
VitreCard = QVitreCard
