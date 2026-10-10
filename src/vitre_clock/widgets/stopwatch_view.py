# -*- coding: utf-8 -*-
"""
Vitre Clock - Precision Stopwatch View
Features high-precision elapsed timer, animated circular ring, lap splits,
and fastest/slowest lap comparison.
"""

import time
import math
from typing import List

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_clock.models import LapRecord


class StopwatchRingWidget(QWidget):
    """Circular ring visualizer with animated second-sweep dial and centisecond display."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(220, 220)
        self.elapsed_ms: int = 0
        self.is_running: bool = False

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

        accent_col = QColor(getattr(self.theme, "accent", "#38bdf8"))
        bg_ring = QColor(255, 255, 255, 15)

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
        time_str = LapRecord.format_ms(self.elapsed_ms)
        font_large = QFont("Inter", 26, QFont.Bold)
        painter.setFont(font_large)
        painter.setPen(QColor("#f8fafc"))
        painter.drawText(QRectF(0, center.y() - 20, w, 32), Qt.AlignCenter, time_str)

        font_sub = QFont("Inter", 11, QFont.Medium)
        painter.setFont(font_sub)
        painter.setPen(QColor("#94a3b8"))
        status_text = _("Stopwatch") if not self.is_running and self.elapsed_ms == 0 else (_("Active") if self.is_running else _("Paused") if False else "Duraklatıldı" if not self.is_running else "Çalışıyor")
        painter.drawText(QRectF(0, center.y() + 14, w, 20), Qt.AlignCenter, status_text)


class StopwatchViewWidget(QWidget):
    """Main Stopwatch tab view."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("stopwatchViewWidget")

        self.is_running: bool = False
        self.start_time: float = 0.0
        self.accumulated_ms: int = 0
        self.last_lap_total_ms: int = 0
        self.laps: List[LapRecord] = []

        self._init_ui()

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.setInterval(20)  # 50 FPS smooth update

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)
        root_layout.setAlignment(Qt.AlignTop)

        # Center Dial
        dial_box = QHBoxLayout()
        dial_box.addStretch(1)
        self.ring_widget = StopwatchRingWidget(theme=self.theme, parent=self)
        dial_box.addWidget(self.ring_widget)
        dial_box.addStretch(1)
        root_layout.addLayout(dial_box)

        # Control Buttons Row: [Sıfırla / Reset]  [Başlat/Duraklat]  [Tur / Lap]
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch(1)

        # Reset button
        self.btn_reset = QPushButton(_("Reset"))
        self.btn_reset.setFixedSize(86, 36)
        self.btn_reset.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_reset.setEnabled(False)
        self.btn_reset.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover:enabled {
                background: rgba(239, 68, 68, 0.20);
                border-color: #ef4444;
                color: #f87171;
            }
            QPushButton:disabled {
                opacity: 0.4;
            }
        """)
        self.btn_reset.clicked.connect(self._on_reset)
        btn_row.addWidget(self.btn_reset)

        # Primary Start / Pause Toggle Button
        self.btn_start = QPushButton(_("Start"))
        self.btn_start.setFixedSize(110, 36)
        self.btn_start.setCursor(QCursor(Qt.PointingHandCursor))
        self._set_start_button_style(False)
        self.btn_start.clicked.connect(self._toggle_start)
        btn_row.addWidget(self.btn_start)

        # Lap button
        self.btn_lap = QPushButton(_("Lap"))
        self.btn_lap.setFixedSize(86, 36)
        self.btn_lap.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_lap.setEnabled(False)
        self.btn_lap.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover:enabled {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
                color: #38bdf8;
            }
            QPushButton:disabled {
                opacity: 0.4;
            }
        """)
        self.btn_lap.clicked.connect(self._on_lap)
        btn_row.addWidget(self.btn_lap)

        btn_row.addStretch(1)
        root_layout.addLayout(btn_row)

        # Laps Section
        laps_hdr = QHBoxLayout()
        laps_hdr.setContentsMargins(4, 6, 4, 0)
        lbl_laps = QLabel(_("Laps"))
        lbl_laps.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc;")
        laps_hdr.addWidget(lbl_laps)
        laps_hdr.addStretch(1)

        self.btn_clear_laps = QPushButton(_("Clear Laps"))
        self.btn_clear_laps.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_clear_laps.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #94a3b8;
                font-size: 11px;
            }
            QPushButton:hover { color: #ef4444; }
        """)
        self.btn_clear_laps.clicked.connect(self._on_clear_laps)
        self.btn_clear_laps.hide()
        laps_hdr.addWidget(self.btn_clear_laps)
        root_layout.addLayout(laps_hdr)

        # Laps Table
        self.table_laps = QTableWidget(0, 3)
        self.table_laps.setHorizontalHeaderLabels([_("Lap"), _("Lap Time"), _("Split Time")])
        self.table_laps.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_laps.verticalHeader().setVisible(False)
        self.table_laps.setSelectionMode(QTableWidget.NoSelection)
        self.table_laps.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_laps.setStyleSheet("""
            QTableWidget {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                color: #f1f5f9;
                gridline-color: rgba(255, 255, 255, 0.06);
                font-size: 12px;
            }
            QHeaderView::section {
                background: rgba(255, 255, 255, 0.06);
                color: #94a3b8;
                font-weight: 700;
                font-size: 11px;
                border: none;
                padding: 6px;
            }
            QTableWidget::item {
                padding: 6px;
            }
        """)
        root_layout.addWidget(self.table_laps, 1)

    def _set_start_button_style(self, running: bool):
        if running:
            self.btn_start.setText(_("Pause"))
            self.btn_start.setStyleSheet("""
                QPushButton {
                    background: #f59e0b;
                    border: none;
                    border-radius: 8px;
                    color: #0f172a;
                    font-size: 13px;
                    font-weight: 800;
                }
                QPushButton:hover { background: #d97706; }
            """)
        else:
            self.btn_start.setText(_("Start"))
            self.btn_start.setStyleSheet("""
                QPushButton {
                    background: #10b981;
                    border: none;
                    border-radius: 8px;
                    color: #ffffff;
                    font-size: 13px;
                    font-weight: 800;
                }
                QPushButton:hover { background: #059669; }
            """)

    def _get_current_ms(self) -> int:
        if self.is_running:
            diff = int((time.perf_counter() - self.start_time) * 1000)
            return self.accumulated_ms + diff
        return self.accumulated_ms

    def _on_tick(self):
        cur_ms = self._get_current_ms()
        self.ring_widget.set_time(cur_ms, self.is_running)

    def _toggle_start(self):
        if self.is_running:
            # Pause
            self.accumulated_ms = self._get_current_ms()
            self.is_running = False
            self._tick_timer.stop()
            self._set_start_button_style(False)
            self.btn_lap.setEnabled(False)
            self.btn_reset.setEnabled(True)
        else:
            # Start
            self.start_time = time.perf_counter()
            self.is_running = True
            self._tick_timer.start()
            self._set_start_button_style(True)
            self.btn_lap.setEnabled(True)
            self.btn_reset.setEnabled(True)

        self._on_tick()

    def _on_reset(self):
        self.is_running = False
        self._tick_timer.stop()
        self.accumulated_ms = 0
        self.last_lap_total_ms = 0
        self._set_start_button_style(False)
        self.btn_reset.setEnabled(False)
        self.btn_lap.setEnabled(False)
        self.ring_widget.set_time(0, False)

    def _on_lap(self):
        cur_ms = self._get_current_ms()
        lap_ms = cur_ms - self.last_lap_total_ms
        self.last_lap_total_ms = cur_ms

        lap_rec = LapRecord(
            lap_num=len(self.laps) + 1,
            lap_ms=lap_ms,
            total_ms=cur_ms
        )
        self.laps.insert(0, lap_rec)
        self._update_laps_table()

    def _update_laps_table(self):
        self.table_laps.setRowCount(len(self.laps))
        if not self.laps:
            self.btn_clear_laps.hide()
            return
        self.btn_clear_laps.show()

        # Find fastest and slowest lap (if >= 2 laps)
        fastest_ms = min(l.lap_ms for l in self.laps) if len(self.laps) >= 2 else -1
        slowest_ms = max(l.lap_ms for l in self.laps) if len(self.laps) >= 2 else -1

        for row, lap in enumerate(self.laps):
            # 1. Lap Number
            item_num = QTableWidgetItem(f"{_('Lap')} {lap.lap_num}")
            item_num.setTextAlignment(Qt.AlignCenter)

            # 2. Lap Time
            item_lap = QTableWidgetItem(LapRecord.format_ms(lap.lap_ms))
            item_lap.setTextAlignment(Qt.AlignCenter)

            # Highlight fastest in emerald, slowest in red
            if lap.lap_ms == fastest_ms and fastest_ms != slowest_ms:
                item_lap.setForeground(QColor("#34d399"))  # Emerald
            elif lap.lap_ms == slowest_ms and fastest_ms != slowest_ms:
                item_lap.setForeground(QColor("#f87171"))  # Red

            # 3. Split Time
            item_split = QTableWidgetItem(LapRecord.format_ms(lap.total_ms))
            item_split.setTextAlignment(Qt.AlignCenter)

            self.table_laps.setItem(row, 0, item_num)
            self.table_laps.setItem(row, 1, item_lap)
            self.table_laps.setItem(row, 2, item_split)

    def _on_clear_laps(self):
        self.laps.clear()
        self.table_laps.setRowCount(0)
        self.btn_clear_laps.hide()

    def retranslate_ui(self):
        self._set_start_button_style(self.is_running)
        self.btn_reset.setText(_("Reset"))
        self.btn_lap.setText(_("Lap"))
        self.btn_clear_laps.setText(_("Clear Laps"))
        self.table_laps.setHorizontalHeaderLabels([_("Lap"), _("Lap Time"), _("Split Time")])
        self._update_laps_table()
