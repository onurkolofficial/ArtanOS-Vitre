"""
LinOS Settings - Real-time Audio VU-Meter Widget
Displays multi-color LED segments (Green -> Yellow -> Red) for input / output levels.
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush
import random


class LiveVuMeter(QWidget):
    """
    Audio VU Meter with segmented LED lights for decibel level monitoring.
    """
    def __init__(self, segment_count: int = 24, parent=None):
        super().__init__(parent)
        self.segment_count = segment_count
        self.level = 0.0  # 0.0 to 1.0
        self.peak = 0.0
        self._is_animating = False

        self.setFixedHeight(14)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._on_tick)

    def set_level(self, level: float):
        self.level = max(0.0, min(1.0, level))
        if self.level > self.peak:
            self.peak = self.level
        self.update()

    def start_test_animation(self, duration_ms: int = 2500):
        self._is_animating = True
        self._timer.start()
        QTimer.singleShot(duration_ms, self.stop_animation)

    def stop_animation(self):
        self._is_animating = False
        self._timer.stop()
        self.level = 0.0
        self.peak = 0.0
        self.update()

    def _on_tick(self):
        if self._is_animating:
            # Simulate natural speech/audio fluctuations
            target = random.uniform(0.2, 0.88)
            self.level += (target - self.level) * 0.35
            if self.level > self.peak:
                self.peak = self.level
            else:
                self.peak = max(0.0, self.peak - 0.02)
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        spacing = 3.0
        total_spacing = spacing * (self.segment_count - 1)
        seg_w = (w - total_spacing) / float(self.segment_count)

        active_count = int(self.level * self.segment_count)
        peak_idx = int(self.peak * self.segment_count)

        for i in range(self.segment_count):
            x = i * (seg_w + spacing)
            seg_rect = QRectF(x, 0, seg_w, h)

            # Determine color by threshold (green, yellow, red)
            ratio = i / float(self.segment_count)
            if ratio < 0.65:
                base_color = QColor("#10b981")  # Green
            elif ratio < 0.85:
                base_color = QColor("#f59e0b")  # Yellow
            else:
                base_color = QColor("#ef4444")  # Red

            is_lit = (i < active_count) or (i == peak_idx and peak_idx > 0)

            if is_lit:
                fill_color = base_color
            else:
                fill_color = QColor(base_color.red(), base_color.green(), base_color.blue(), 35)

            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(fill_color))
            painter.drawRoundedRect(seg_rect, 2, 2)
