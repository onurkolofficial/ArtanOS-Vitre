"""
Vitre Desktop Environment - VitreBadge (Frosted Pill / Status Tag)
Features:
  - Frosted pill badge for statuses, tags, categories, and count indicators
  - Variants: 'primary', 'secondary', 'success', 'warning', 'danger'
  - Optional leading status dot
  - Drop-in QLabel subclass
"""

from typing import Optional, Union
from PySide6.QtWidgets import QLabel, QWidget
from PySide6.QtCore import Qt, QRectF, QSize, QPointF, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics, QCursor

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


class VitreBadge(QLabel, VitreElementMixin):
    """
    Frosted glass pill badge for statuses, tags, categories, count indicators,
    and clickable interactive pill filters/toggles.
    Supports unique ID registration and querying via VitreBadge.getId("element_id").
    """

    clicked = Signal()

    def __init__(
        self,
        text: str = "",
        variant: str = "secondary",
        dot: bool = False,
        clickable: bool = False,
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(text, parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._variant = variant.lower()
        self._show_dot = bool(dot)
        self._clickable = bool(clickable)
        self._hovered = False
        self._pressed = False

        if self._clickable:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = self.font()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        self.setFixedHeight(22)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_clickable(self, clickable: bool):
        self._clickable = bool(clickable)
        self.setCursor(QCursor(Qt.PointingHandCursor if self._clickable else Qt.ArrowCursor))
        self.setMouseTracking(self._clickable)
        self.update()

    def enterEvent(self, event):
        if self._clickable:
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._clickable:
            self._hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self._clickable and event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._clickable and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_variant(self, variant: str):
        self._variant = str(variant).lower()
        self.update()

    def set_dot(self, show: bool):
        self._show_dot = bool(show)
        self.update()

    def _is_dark(self) -> bool:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.mode.value == "dark"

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
        palette = getattr(self, "_palette", VitreTheme.current())
        is_dark = (palette.mode.value == "dark")
        var = self._variant

        # Resolve Colors based on variant using centralized Colors engine
        if var == "primary":
            dot_color = Colors.to_qcolor(palette.accent)
            bg = Colors.to_qcolor(palette.accent, alpha=0.14)
            border = Colors.to_qcolor(palette.accent, alpha=0.31)
            text_color = Colors.to_qcolor(palette.accent_hover if is_dark else palette.accent)
        elif var == "success":
            dot_color = Colors.to_qcolor(palette.success)
            bg = Colors.to_qcolor(palette.success, alpha=0.14)
            border = Colors.to_qcolor(palette.success, alpha=0.31)
            text_color = dot_color
        elif var == "warning":
            dot_color = Colors.to_qcolor(palette.warning)
            bg = Colors.to_qcolor(palette.warning, alpha=0.14)
            border = Colors.to_qcolor(palette.warning, alpha=0.31)
            text_color = dot_color
        elif var == "danger":
            dot_color = Colors.to_qcolor(palette.danger)
            bg = Colors.to_qcolor(palette.danger, alpha=0.14)
            border = Colors.to_qcolor(palette.danger, alpha=0.31)
            text_color = dot_color
        else:  # secondary
            bg = Colors.to_qcolor(palette.bg_surface_hover)
            border = Colors.to_qcolor(palette.border)
            text_color = Colors.to_qcolor(palette.text_primary)
            dot_color = Colors.to_qcolor(palette.text_secondary)

        if self._clickable:
            if self._pressed:
                bg = QColor(bg.red(), bg.green(), bg.blue(), min(255, bg.alpha() + 50))
                border = QColor(border.red(), border.green(), border.blue(), min(255, border.alpha() + 60))
            elif self._hovered:
                bg = QColor(bg.red(), bg.green(), bg.blue(), min(255, bg.alpha() + 25))
                border = QColor(border.red(), border.green(), border.blue(), min(255, border.alpha() + 40))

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
VitreBadge = VitreBadge
