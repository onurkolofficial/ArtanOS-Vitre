"""
Vitre Desktop Environment - QVitreSlider (Modern Theme-Reactive Jump-to-Click Slider)
Features:
  - Jump-to-click: Clicking anywhere on the track immediately moves the handle to that level
  - Sleek thick vertical line / pill handle (capsule bar) instead of a circular ball
  - Active track (sub-page) highlighted in accent blue with clean 4px thickness
  - Full theme reactivity: adjusts contrast and colors on theme changes
  - 100% compatible drop-in subclass of QSlider
"""

import sys
from typing import Union, Optional
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider, QApplication, QWidget
from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QSize, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QMouseEvent, QCursor


def _parse_rgba(s: str) -> QColor:
    if not isinstance(s, str):
        return QColor("#3b82f6")
    s = s.strip()
    if s.startswith("rgba"):
        try:
            parts = s.replace("rgba(", "").replace(")", "").split(",")
            r = int(parts[0].strip())
            g = int(parts[1].strip())
            b = int(parts[2].strip())
            a_raw = float(parts[3].strip())
            a = int(a_raw * 255 if a_raw <= 1.0 else a_raw)
            return QColor(r, g, b, a)
        except Exception:
            return QColor("#3b82f6")
    return QColor(s)


class QVitreSlider(QSlider):
    """
    Modern slider component with direct jump-to-click and a thick-line rounded pill handle.
    """
    def __init__(self, orientation=Qt.Horizontal, theme=None, parent=None):
        # Support passing theme as first argument if QSlider(parent) style is used
        if isinstance(orientation, QWidget):
            parent = orientation
            orientation = Qt.Horizontal
        super().__init__(orientation, parent)
        self.theme = theme
        self.setObjectName("vitreSlider")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self._hovered = False
        self._dragging = False

        if orientation == Qt.Horizontal:
            self.setFixedHeight(24)
        else:
            self.setFixedWidth(24)

        # Reset QSlider native/stylesheet styling on vitreSlider so paintEvent has 100% control
        self.setStyleSheet("""
            QSlider#vitreSlider {
                background: transparent;
                border: none;
            }
            QSlider#vitreSlider::groove:horizontal, QSlider#vitreSlider::groove:vertical {
                background: transparent;
                border: none;
                height: 0px;
                width: 0px;
            }
            QSlider#vitreSlider::sub-page:horizontal, QSlider#vitreSlider::sub-page:vertical {
                background: transparent;
                border: none;
            }
            QSlider#vitreSlider::handle:horizontal, QSlider#vitreSlider::handle:vertical {
                background: transparent;
                border: none;
                width: 0px;
                height: 0px;
            }
        """)

        # Auto subscribe to theme_changed event bus if available
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("theme_changed", self._on_bus_theme_changed)
        except Exception:
            pass

    def _on_bus_theme_changed(self, mode):
        self.update_theme(mode)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def _pixel_pos_to_value(self, pos_pixel: float) -> int:
        """Calculates slider value from pixel coordinate along the track."""
        span_min = self.minimum()
        span_max = self.maximum()
        if span_max <= span_min:
            return span_min

        handle_margin = 8
        if self.orientation() == Qt.Horizontal:
            track_length = max(1.0, float(self.width() - 2 * handle_margin))
            offset = max(0.0, min(track_length, float(pos_pixel - handle_margin)))
            ratio = offset / track_length
        else:
            track_length = max(1.0, float(self.height() - 2 * handle_margin))
            # Vertical slider has max at top, min at bottom
            offset = max(0.0, min(track_length, float(self.height() - handle_margin - pos_pixel)))
            ratio = offset / track_length

        val = span_min + ratio * (span_max - span_min)
        return int(round(val))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.setSliderDown(True)
            try:
                self.grabMouse()
            except Exception:
                pass
            pos_coord = event.position().x() if hasattr(event, "position") else event.x()
            if self.orientation() == Qt.Vertical:
                pos_coord = event.position().y() if hasattr(event, "position") else event.y()
            new_val = self._pixel_pos_to_value(pos_coord)
            self.setValue(new_val)
            self.sliderMoved.emit(new_val)
            self.sliderPressed.emit()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging or (event.buttons() & Qt.LeftButton):
            pos_coord = event.position().x() if hasattr(event, "position") else event.x()
            if self.orientation() == Qt.Vertical:
                pos_coord = event.position().y() if hasattr(event, "position") else event.y()
            new_val = self._pixel_pos_to_value(pos_coord)
            if new_val != self.value():
                self.setValue(new_val)
                self.sliderMoved.emit(new_val)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            if self._dragging:
                self._dragging = False
                self.setSliderDown(False)
                try:
                    self.releaseMouse()
                except Exception:
                    pass
                self.sliderReleased.emit()
                self.update()
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
            is_light = tokens.get("is_light", False)
            accent_color = _parse_rgba(tokens.get("accent", "#3b82f6"))
        except Exception:
            is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
            is_light = not is_dark
            accent_color = QColor("#3b82f6")

        groove_bg = QColor(0, 0, 0, 30) if is_light else QColor(255, 255, 255, 28)
        is_active_state = self._dragging or self._hovered

        handle_margin = 8
        val_range = max(1, self.maximum() - self.minimum())
        ratio = max(0.0, min(1.0, float(self.value() - self.minimum()) / float(val_range)))

        if self.orientation() == Qt.Horizontal:
            track_y = (self.height() - 4) // 2
            track_w = self.width() - 2 * handle_margin
            handle_cx = handle_margin + ratio * track_w

            # 1. Background groove (4px height, rounded)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(groove_bg))
            painter.drawRoundedRect(QRectF(handle_margin, track_y, track_w, 4), 2, 2)

            # 2. Active filled track (sub-page) in blue / accent
            active_w = handle_cx - handle_margin
            if active_w > 0:
                painter.setBrush(QBrush(accent_color))
                painter.drawRoundedRect(QRectF(handle_margin, track_y, active_w, 4), 2, 2)

            # 3. Handle / Thumb: Sleek thick vertical line / capsule
            # Width: 5px (6px when active), Height: 16px (18px when active)
            bar_w = 6.0 if is_active_state else 5.0
            bar_h = 18.0 if is_active_state else 16.0
            bar_x = handle_cx - bar_w / 2.0
            bar_y = (self.height() - bar_h) / 2.0

            # Subtle shadow / glow behind handle
            if is_active_state:
                painter.setBrush(QColor(59, 130, 246, 70))
                painter.drawRoundedRect(QRectF(bar_x - 1.5, bar_y - 1.5, bar_w + 3.0, bar_h + 3.0), 3.5, 3.5)

            # Handle body
            handle_color = QColor(255, 255, 255)
            painter.setBrush(QBrush(handle_color))
            painter.setPen(QPen(QColor(0, 0, 0, 40) if is_light else QColor(0, 0, 0, 80), 0.8))
            painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_w / 2.0, bar_w / 2.0)

        else:
            # Vertical slider
            track_x = (self.width() - 4) // 2
            track_h = self.height() - 2 * handle_margin
            handle_cy = self.height() - handle_margin - ratio * track_h

            # 1. Background groove
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(groove_bg))
            painter.drawRoundedRect(QRectF(track_x, handle_margin, 4, track_h), 2, 2)

            # 2. Active filled track (bottom to handle)
            active_h = (self.height() - handle_margin) - handle_cy
            if active_h > 0:
                painter.setBrush(QBrush(accent_color))
                painter.drawRoundedRect(QRectF(track_x, handle_cy, 4, active_h), 2, 2)

            # 3. Handle / Thumb: Sleek thick horizontal bar / capsule
            bar_w = 18.0 if is_active_state else 16.0
            bar_h = 6.0 if is_active_state else 5.0
            bar_x = (self.width() - bar_w) / 2.0
            bar_y = handle_cy - bar_h / 2.0

            if is_active_state:
                painter.setBrush(QColor(59, 130, 246, 70))
                painter.drawRoundedRect(QRectF(bar_x - 1.5, bar_y - 1.5, bar_w + 3.0, bar_h + 3.0), 3.5, 3.5)

            handle_color = QColor(255, 255, 255)
            painter.setBrush(QBrush(handle_color))
            painter.setPen(QPen(QColor(0, 0, 0, 40) if is_light else QColor(0, 0, 0, 80), 0.8))
            painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_h / 2.0, bar_h / 2.0)

        painter.end()


# Aliases for convenience
VitreSlider = QVitreSlider
