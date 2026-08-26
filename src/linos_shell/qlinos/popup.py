"""
QLinOSPopup — Tüm flyout'ların atası (tray / quick-settings / calendar / notification-center).
Konumlandırma + show/hide + raise + update tek yerden.
"""

from PySide6.QtCore import QPoint
from .base import QLinOSWindow


class QLinOSPopup(QLinOSWindow):
    """Frosted popup. hide() ile başlar, show_at(x,y) ile gösterir."""

    def __init__(self, theme, width: int, height: int, parent=None):
        super().__init__(theme=theme, parent=parent)
        self.setFixedSize(width, height)
        self.hide()

    def show_at(self, x: int, y: int):
        self.move(x, y)
        self.raise_()
        self.show()
        self.update()

    def anchored_show(self, anchor_widget, offset_x: int = 0, offset_y: int = 8, prefer_below: bool = True):
        """anchor_widget'e göre konumla ve göster."""
        desktop = self.window()
        if not desktop or not anchor_widget:
            self.show_at(12, 60)
            return
        pos = anchor_widget.mapTo(desktop, QPoint(0, 0))
        x = min(desktop.width() - self.width() - 8, max(8, pos.x() + offset_x))
        if prefer_below:
            y = anchor_widget.geometry().bottom() + offset_y if hasattr(anchor_widget, "geometry") else pos.y() + anchor_widget.height() + offset_y
        else:
            y = pos.y() - self.height() - offset_y
        self.show_at(x, y)
