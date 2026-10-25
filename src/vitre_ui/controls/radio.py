"""
Vitre Desktop Environment - VitreRadioButton (Modern Frosted Glass Radio Button)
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

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    """Parses color using centralized Colors engine."""
    if not val:
        return Colors.to_qcolor(fallback)
    return Colors.to_qcolor(val)


class VitreRadioButton(QRadioButton, VitreElementMixin):
    """
    Modern frosted glass radio button.
    Supports unique ID registration and querying via VitreRadioButton.getId("element_id").
    """

    def __init__(
        self,
        text: str = "",
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(text, parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._hovered = False
        self._pressed = False

        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        font = self.font()
        font.setPointSize(12)
        self.setFont(font)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _is_dark(self) -> bool:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.mode.value == "dark"

    def _get_accent(self) -> str:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.accent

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
        pal = getattr(self, "_palette", VitreTheme.current())
        accent_q = Colors.to_qcolor(accent)
        if not is_enabled:
            bg_color = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border_color = QColor(255, 255, 255, 15) if is_dark else QColor(0, 0, 0, 15)
            text_color = Colors.to_qcolor(pal.text_muted)
        elif checked:
            bg_color = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 14)
            border_color = accent_q
            text_color = Colors.to_qcolor(pal.text_primary)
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
            text_color = Colors.to_qcolor(pal.text_primary)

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


# Aliases
VitreRadio = VitreRadioButton

__all__ = ["VitreRadioButton", "VitreRadio"]
