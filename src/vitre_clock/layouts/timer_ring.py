# -*- coding: utf-8 -*-
"""
Vitre Clock - Countdown Timer Ring Widget (TimerRingWidget)
Circular gauge visualizer showing remaining time ratio, center digital countdown,
and distinct visual states (running, paused, expired).
"""

from typing import Optional

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor, QPen, QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.theme import VitreTheme, VitrePalette


class TimerRingWidget(QWidget):
    """Circular ring visualizer with remaining time ratio arc and center countdown readout."""

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(220, 220)
        self.total_seconds: int = 300
        self.remaining_seconds: int = 300
        self.is_running: bool = False
        self.is_finished: bool = False

        self._palette: VitrePalette = VitreTheme.current()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_state(self, remaining: int, total: int, running: bool, finished: bool = False):
        self.remaining_seconds = max(0, remaining)
        self.total_seconds = max(1, total)
        self.is_running = running
        self.is_finished = finished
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
        painter.setPen(QPen(bg_ring, 6.5, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, radius, radius)

        # 2. Progress Arc (Remaining percentage)
        ratio = self.remaining_seconds / float(self.total_seconds)
        span_angle = int(-ratio * 360 * 16)
        start_angle = 90 * 16

        if self.is_finished:
            arc_col = QColor(pal.danger)
        elif self.is_running:
            arc_col = accent_col
        else:
            arc_col = QColor("#f59e0b")

        painter.setPen(QPen(arc_col, 6.5, Qt.SolidLine, Qt.RoundCap))
        arc_rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
        painter.drawArc(arc_rect, start_angle, span_angle)

        # 3. Center Digital Display
        hrs = self.remaining_seconds // 3600
        mins = (self.remaining_seconds % 3600) // 60
        secs = self.remaining_seconds % 60
        if hrs > 0:
            time_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"
        else:
            time_str = f"{mins:02d}:{secs:02d}"

        font_large = QFont("Inter", 30 if hrs == 0 else 24, QFont.Bold)
        painter.setFont(font_large)
        painter.setPen(QColor(pal.text_primary))
        painter.drawText(QRectF(0, center.y() - 20, w, 32), Qt.AlignCenter, time_str)

        font_sub = QFont("Inter", 11, QFont.Medium)
        painter.setFont(font_sub)
        if self.is_finished:
            painter.setPen(QColor(pal.danger))
            sub_text = _("Timer Finished")
        elif self.is_running:
            painter.setPen(accent_col)
            sub_text = _("Active")
        else:
            painter.setPen(QColor(pal.text_muted))
            sub_text = _("Paused") if self.remaining_seconds < self.total_seconds else _("Timer")
        painter.drawText(QRectF(0, center.y() + 16, w, 20), Qt.AlignCenter, sub_text)


__all__ = ["TimerRingWidget"]
