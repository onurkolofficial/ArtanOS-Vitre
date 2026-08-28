"""
QLinOSPopup — Tüm flyout'ların atası (tray / quick-settings / calendar / notification-center).
Konumlandırma + show/hide + raise + update tek yerden.
"""

from PySide6.QtCore import QPoint
from .base import QLinOSWindow
from .animation import WidgetAnimator


class QLinOSPopup(QLinOSWindow):
    """Frosted popup. hide() ile başlar, show_at(x,y) veya animate_show(x,y) ile gösterir."""

    def __init__(self, theme, width: int, height: int, parent=None):
        super().__init__(theme=theme, parent=parent)
        self.setFixedSize(width, height)
        self.animator = WidgetAnimator(self)
        self.hide()

    def show_at(self, x: int, y: int):
        self.move(x, y)
        self.raise_()
        self.show()
        self.update()

    def animate_show_at(self, x: int, y: int, slide_offset_y: int = -12, duration: int = 200, callback=None):
        """Animates into position (x, y) with slide and opacity fade-in."""
        start_pos = QPoint(x, y + slide_offset_y)
        end_pos = QPoint(x, y)
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide_at(self, slide_offset_y: int = -10, duration: int = 160, callback=None):
        """Animates out with slide and opacity fade-out, then hides."""
        end_pos = QPoint(self.x(), self.y() + slide_offset_y)
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def anchored_show(self, anchor_widget, offset_x: int = 0, offset_y: int = 8, prefer_below: bool = True, animated: bool = True):
        """anchor_widget'e göre konumla ve göster."""
        desktop = self.window()
        if not desktop or not anchor_widget:
            if animated:
                self.animate_show_at(12, 60)
            else:
                self.show_at(12, 60)
            return
        pos = anchor_widget.mapTo(desktop, QPoint(0, 0))
        x = min(desktop.width() - self.width() - 8, max(8, pos.x() + offset_x))
        if prefer_below:
            y = anchor_widget.geometry().bottom() + offset_y if hasattr(anchor_widget, "geometry") else pos.y() + anchor_widget.height() + offset_y
            slide = -12
        else:
            y = pos.y() - self.height() - offset_y
            slide = 12
        if animated:
            self.animate_show_at(x, y, slide_offset_y=slide)
        else:
            self.show_at(x, y)

