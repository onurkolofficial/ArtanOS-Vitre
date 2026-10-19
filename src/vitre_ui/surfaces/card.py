"""
Vitre Desktop Environment - VitreCard (Frosted Glass Container Card)
Features:
  - Frosted translucent card container matching Windows 11 / macOS glass cards
  - Delicate hairline glass border and rounded corners (12px default)
  - Optional hoverable / clickable mode with clicked signal
  - Drop-in QFrame subclass
"""

from typing import Optional
from PySide6.QtWidgets import QFrame, QWidget
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QCursor

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreColumn


class VitreCard(QFrame, VitreElementMixin):
    """
    Frosted acrylic container card for grouping controls, list items, and settings sections.
    Supports unique ID registration and querying via VitreCard.getId("element_id").
    """

    clicked = Signal()

    @staticmethod
    def card_layout(card: "VitreCard", margin: int = 14, spacing: int = 10) -> VitreColumn:
        """Ergonomic helper to attach a standardized VitreColumn to a VitreCard."""
        layout = VitreColumn(card)
        layout.set_margins(margin)
        layout.set_spacing(spacing)
        return layout

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        hoverable: bool = False,
        theme=None,
        radius: float = 12.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._hoverable = hoverable
        self._hovered = False
        self._pressed = False
        self._radius = float(radius)

        if hoverable:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_hoverable(self, val: bool):
        self._hoverable = bool(val)
        self.setCursor(QCursor(Qt.PointingHandCursor if val else Qt.ArrowCursor))
        self.setMouseTracking(bool(val))
        self.update()

    def set_radius(self, val: float):
        self._radius = float(val)
        self.update()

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
        palette = getattr(self, "_palette", VitreTheme.current())

        if self._hoverable:
            if self._pressed:
                bg = Colors.to_qcolor(palette.bg_surface_active)
                border = Colors.to_qcolor(palette.border_bright)
            elif self._hovered:
                bg = Colors.to_qcolor(palette.bg_surface_hover)
                border = Colors.to_qcolor(palette.border_bright)
            else:
                bg = Colors.to_qcolor(palette.bg_card)
                border = Colors.to_qcolor(palette.border)
        else:
            bg = Colors.to_qcolor(palette.bg_card)
            border = Colors.to_qcolor(palette.border)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)


# Alias
VitreCard = VitreCard
