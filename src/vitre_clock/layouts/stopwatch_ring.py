# -*- coding: utf-8 -*-
"""
Vitre Clock - Precision Stopwatch Ring Visualizer (StopwatchRingWidget)
Circular gauge displaying running sweep arc, elapsed centiseconds, and active state.
"""

from typing import Optional

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor, QPen, QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_clock.core.time_utils import format_ms


class StopwatchRingWidget(QWidget):
    """Circular ring visualizer with animated second-sweep dial and centisecond display."""

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(220, 220)
        self.elapsed_ms: int = 0
        self.is_running: bool = False

        self._palette: VitrePalette = VitreTheme.current()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_time(self, ms: int, running: bool):
        self.elapsed_ms = ms
        self.is_running = running
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        w = self.width()
        h = self.height()
        center = QPointF(w / 2.0, h / 2.0)
        radius = (min(w, h) - 16) / 2.0

        pal = getattr(self, "_palette", VitreTheme.current())
        accent_col = QColor(pal.accent)
        bg_ring = QColor(255, 255, 255, 18) if pal.is_dark else QColor(0, 0, 0, 18)

        # 1. Background full circle track
        painter.setPen(QPen(bg_ring, 6.0, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, radius, radius)

        # 2. Progress Arc (60s loop)
        seconds_frac = (self.elapsed_ms % 60000) / 60000.0
        span_angle = int(-seconds_frac * 360 * 16)
        start_angle = 90 * 16

        arc_col = QColor("#10b981") if self.is_running else accent_col
        painter.setPen(QPen(arc_col, 6.0, Qt.SolidLine, Qt.RoundCap))
        arc_rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
        painter.drawArc(arc_rect, start_angle, span_angle)

        # 3. Center Digital Display
        time_str = format_ms(self.elapsed_ms)
        font_large = QFont("Inter", 26, QFont.Bold)
        painter.setFont(font_large)
        painter.setPen(QColor(pal.text_primary))
        painter.drawText(QRectF(0, center.y() - 20, w, 32), Qt.AlignCenter, time_str)

        font_sub = QFont("Inter", 11, QFont.Medium)
        painter.setFont(font_sub)
        painter.setPen(QColor(pal.text_muted))
        if self.is_running:
            status_text = _("Active")
        elif self.elapsed_ms > 0:
            status_text = _("Paused")
        else:
            status_text = _("Stopwatch")
        painter.drawText(QRectF(0, center.y() + 14, w, 20), Qt.AlignCenter, status_text)


__all__ = ["StopwatchRingWidget"]
