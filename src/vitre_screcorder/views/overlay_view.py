# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Area Selection Overlay (views/overlay_view.py)
Provides a fullscreen overlay for drawing a crop rectangle over a frozen, pristine
desktop screen capture. Zero latency, zero flicker, and 100% artifact-free.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QBrush,
    QPainterPath,
    QCursor,
    QFont,
    QPixmap,
)
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_shell.core.i18n import _
from src.vitre_screcorder.core.capturer import screenshot_engine


class VitreAreaOverlay(QWidget):
    """
    Fullscreen frozen-frame overlay enabling crisp rubberband area selection.
    """

    area_selected = Signal(QRect)
    screenshot_taken = Signal(str)
    selection_cancelled = Signal()

    def __init__(
        self,
        mode: str = "screenshot",
        source_pixmap: Optional[QPixmap] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.mode = mode
        self.setWindowTitle("Vitre Screen Capture Area")
        self._start_pos: QPoint = QPoint()
        self._current_pos: QPoint = QPoint()
        self._is_drawing = False
        self._bar_geometry: Optional[QRect] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        # Grab or store pristine desktop pixmap
        if source_pixmap and not source_pixmap.isNull():
            self._screen_pixmap = source_pixmap
        else:
            screen = QApplication.primaryScreen()
            self._screen_pixmap = screen.grabWindow(0) if screen else QPixmap()

        self._sync_geometry()

    def set_bar_geometry(self, rect: Optional[QRect]):
        """Sets the bounding box of the top HUD bar to avoid stealing clicks over buttons."""
        self._bar_geometry = rect

    def update_source_pixmap(self, new_pixmap: QPixmap, mode: str = "screenshot"):
        """Refreshes the frozen background pixmap and resets selection state."""
        self.mode = mode
        if new_pixmap and not new_pixmap.isNull():
            self._screen_pixmap = new_pixmap
        self._start_pos = QPoint()
        self._current_pos = QPoint()
        self._is_drawing = False
        self._sync_geometry()
        self.update()

    def _sync_geometry(self):
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def get_selected_rect(self) -> QRect:
        if self._start_pos.isNull() and self._current_pos.isNull():
            return QRect()
        x = min(self._start_pos.x(), self._current_pos.x())
        y = min(self._start_pos.y(), self._current_pos.y())
        w = abs(self._current_pos.x() - self._start_pos.x())
        h = abs(self._current_pos.y() - self._start_pos.y())
        return QRect(x, y, w, h)

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        # Never intercept clicks that target the floating HUD control bar
        if self._bar_geometry and self._bar_geometry.contains(pos):
            event.ignore()
            return

        if event.button() == Qt.MouseButton.RightButton:
            self._is_drawing = False
            self.hide()
            self.selection_cancelled.emit()
            self.close()
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self._is_drawing = True
            self._start_pos = pos
            self._current_pos = pos
            self.update()
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if not self._is_drawing:
            if self._bar_geometry and self._bar_geometry.contains(pos):
                self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
                event.ignore()
                return
            else:
                self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        if self._is_drawing:
            self._current_pos = pos
            self.update()
            event.accept()

    def mouseReleaseEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if not self._is_drawing and self._bar_geometry and self._bar_geometry.contains(pos):
            event.ignore()
            return

        if self._is_drawing and event.button() == Qt.MouseButton.LeftButton:
            self._is_drawing = False
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self._current_pos = pos
            rect = self.get_selected_rect()

            if rect.width() >= 10 and rect.height() >= 10:
                self.hide()
                if self.mode == "screenshot":
                    saved = screenshot_engine.capture_area(rect, source_pixmap=self._screen_pixmap)
                    if saved:
                        self.screenshot_taken.emit(str(saved))
                    self.area_selected.emit(rect)
                else:
                    self.area_selected.emit(rect)
                self.close()
            else:
                # Single accidental click with no real dragging: clear and keep backdrop active
                self._start_pos = QPoint()
                self._current_pos = QPoint()
                self.update()

            event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._is_drawing = False
            self.hide()
            self.selection_cancelled.emit()
            self.close()
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # 1. Base pristine captured screen
        if not self._screen_pixmap.isNull():
            painter.drawPixmap(0, 0, self._screen_pixmap)

        rect = self.get_selected_rect()

        if rect.isValid() and rect.width() > 1 and rect.height() > 1:
            # 2. Dim outside selection
            dim_path = QPainterPath()
            dim_path.addRect(self.rect())
            sel_path = QPainterPath()
            sel_path.addRect(rect)
            outer_dim = dim_path.subtracted(sel_path)
            painter.fillPath(outer_dim, QColor(10, 16, 28, 140))

            # 3. Cyan selection bounding box
            pen = QPen(QColor(56, 189, 248, 240), 2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect)

            # 4. Dimension badge
            dim_text = f"{rect.width()} × {rect.height()} px"
            font = QFont("Inter, sans-serif", 10, QFont.Weight.Bold)
            painter.setFont(font)
            badge_w = 110
            badge_h = 24
            badge_x = rect.x() + (rect.width() - badge_w) // 2
            badge_y = rect.y() + rect.height() + 8
            if badge_y + badge_h > self.height() - 10:
                badge_y = max(10, rect.y() - badge_h - 8)

            badge_rect = QRect(badge_x, badge_y, badge_w, badge_h)
            painter.setPen(QPen(QColor(56, 189, 248, 120), 1.0))
            painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
            painter.drawRoundedRect(badge_rect, 6, 6)
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(badge_rect, Qt.AlignCenter, dim_text)

        else:
            # Subtle overall dimming (Background emphasis / focus backdrop)
            painter.fillRect(self.rect(), QColor(10, 16, 28, 100))

            # Centered helper prompt at bottom of screen (never collides with top HUD bar)
            font = QFont("Inter, sans-serif", 11, QFont.Weight.DemiBold)
            painter.setFont(font)
            hint_text = _("Drag with left mouse button to select area • Press ESC to cancel")
            fm = painter.fontMetrics()
            pill_w = fm.horizontalAdvance(hint_text) + 32
            pill_h = 36
            pill_x = (self.width() - pill_w) // 2
            pill_y = max(60, self.height() - 75)
            pill_rect = QRect(pill_x, pill_y, pill_w, pill_h)

            painter.setPen(QPen(QColor(56, 189, 248, 140), 1.0))
            painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
            painter.drawRoundedRect(pill_rect, 10, 10)
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(pill_rect, Qt.AlignCenter, hint_text)

        painter.end()


__all__ = [
    "VitreAreaOverlay",
]

