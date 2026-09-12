# -*- coding: utf-8 -*-
"""
Vitre System Manager - Live Performance Sparkline & History Graph
Renders smooth, anti-aliased 60-point rolling history curves with gradient underfill,
gridlines, current value glow indicator, and peak tracking.
"""

from collections import deque
from typing import Optional

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient,
    QFont, QFontMetrics
)


class MetricGraphWidget(QWidget):
    """
    Real-time rolling history chart with smooth gradient under-fill and glowing point.
    """
    def __init__(
        self,
        max_points: int = 60,
        accent_color: str = "#38bdf8",
        unit: str = "%",
        theme=None,
        parent=None
    ):
        super().__init__(parent)
        self.max_points = max(10, int(max_points))
        self.accent_color_hex = accent_color
        self.unit = unit
        self.theme = theme

        self._history = deque([0.0] * self.max_points, maxlen=self.max_points)
        self._current_val: float = 0.0
        self._peak_val: float = 0.0

        self.setMinimumHeight(110)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def set_accent_color(self, hex_color: str):
        self.accent_color_hex = hex_color
        self.update()

    def update_theme(self, theme):
        self.theme = theme
        self.update()

    def push_value(self, val: float):
        """Pushes a new value (0.0 to 100.0) into the rolling buffer."""
        clean_val = max(0.0, min(100.0, float(val)))
        self._current_val = clean_val
        self._peak_val = max(self._peak_val, clean_val)
        self._history.append(clean_val)
        self.update()

    def clear(self):
        self._history = deque([0.0] * self.max_points, maxlen=self.max_points)
        self._current_val = 0.0
        self._peak_val = 0.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        w = self.width()
        h = self.height()
        if w < 20 or h < 20:
            return

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        # Color definitions
        accent = QColor(self.accent_color_hex)
        grid_col = QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 22)
        text_col = QColor(71, 85, 105) if is_light else QColor(148, 163, 184)
        bg_col = QColor(0, 0, 0, 15) if is_light else QColor(15, 23, 42, 60)
        border_col = QColor(0, 0, 0, 25) if is_light else QColor(255, 255, 255, 20)

        # Draw card container
        card_rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        painter.setPen(QPen(border_col, 1))
        painter.setBrush(QBrush(bg_col))
        painter.drawRoundedRect(card_rect, 8.0, 8.0)

        # Plot margins
        pad_top = 18.0
        pad_bottom = 12.0
        pad_left = 32.0
        pad_right = 14.0

        plot_w = w - (pad_left + pad_right)
        plot_h = h - (pad_top + pad_bottom)
        if plot_w <= 0 or plot_h <= 0:
            return

        # 1. Grid Lines (100%, 75%, 50%, 25%, 0%)
        painter.setPen(QPen(grid_col, 1, Qt.DashLine))
        font = QFont("Inter", 8)
        painter.setFont(font)

        for pct in [100, 50, 0]:
            y = pad_top + (1.0 - (pct / 100.0)) * plot_h
            painter.drawLine(QPointF(pad_left, y), QPointF(pad_left + plot_w, y))

            # Label on left
            painter.setPen(text_col)
            painter.drawText(QRectF(2, y - 8, pad_left - 6, 16), Qt.AlignRight | Qt.AlignVCenter, f"{pct}%")
            painter.setPen(QPen(grid_col, 1, Qt.DashLine))

        # 2. Build Polyline and Curve Path
        pts = list(self._history)
        n = len(pts)
        if n < 2:
            return

        step_x = plot_w / (self.max_points - 1)
        points = []
        for i, val in enumerate(pts):
            x = pad_left + i * step_x
            y = pad_top + (1.0 - (val / 100.0)) * plot_h
            points.append(QPointF(x, y))

        # Create line path
        line_path = QPainterPath()
        line_path.moveTo(points[0])
        for p in points[1:]:
            line_path.lineTo(p)

        # Create filled area path
        fill_path = QPainterPath()
        fill_path.moveTo(QPointF(points[0].x(), pad_top + plot_h))
        fill_path.lineTo(points[0])
        for p in points[1:]:
            fill_path.lineTo(p)
        fill_path.lineTo(QPointF(points[-1].x(), pad_top + plot_h))
        fill_path.closeSubpath()

        # Gradient Underfill
        grad = QLinearGradient(0, pad_top, 0, pad_top + plot_h)
        col_top = QColor(accent)
        col_top.setAlpha(85)
        col_bot = QColor(accent)
        col_bot.setAlpha(5)
        grad.setColorAt(0.0, col_top)
        grad.setColorAt(1.0, col_bot)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawPath(fill_path)

        # Draw Stroke Line
        stroke_pen = QPen(accent, 2.0)
        stroke_pen.setCapStyle(Qt.RoundCap)
        stroke_pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(stroke_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(line_path)

        # 3. Glowing current-point indicator
        last_pt = points[-1]
        # Outer glow
        glow_col = QColor(accent)
        glow_col.setAlpha(70)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(glow_col))
        painter.drawEllipse(last_pt, 6.0, 6.0)

        # Center dot
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawEllipse(last_pt, 3.0, 3.0)

        # 4. Top Header Info (Current value + Peak)
        painter.setFont(QFont("Inter", 9, QFont.Bold))
        painter.setPen(accent)
        val_text = f"{self._current_val:.1f} {self.unit}"
        painter.drawText(QRectF(pad_left, 3, 160, 16), Qt.AlignLeft | Qt.AlignVCenter, val_text)

        painter.setFont(QFont("Inter", 8))
        painter.setPen(text_col)
        peak_text = f"60s Peak: {self._peak_val:.1f}%"
        painter.drawText(QRectF(w - pad_right - 140, 3, 140, 16), Qt.AlignRight | Qt.AlignVCenter, peak_text)
