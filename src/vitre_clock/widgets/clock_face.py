# -*- coding: utf-8 -*-
"""
Vitre Clock - Analog and Digital Clock Widgets
Provides rich vector-drawn analog clock and typography-centric digital clock.
"""

import math
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSize, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics

from src.vitre_shell.core.i18n import _


class AnalogClockWidget(QWidget):
    """
    High-DPI vector-rendered modern analog clock face with smooth ticking,
    accent-tinted hands, hour numerals, and frosted background.
    """

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("analogClockWidget")
        self.setAttribute(Qt.WA_Hover, True)
        self.setMinimumSize(180, 180)
        self.setMaximumSize(320, 320)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(100)  # Smooth 10fps update for responsive hands

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        w = self.width()
        h = self.height()
        size = min(w, h) - 16
        if size <= 30:
            return

        center_x = w / 2.0
        center_y = h / 2.0
        radius = size / 2.0

        # Colors from theme or dark/light fallback
        is_dark = True
        try:
            if hasattr(self.theme, "mode"):
                is_dark = (self.theme.mode == "dark")
        except Exception:
            pass

        accent_col = QColor(getattr(self.theme, "accent", "#38bdf8"))
        bg_col = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 8)
        dial_border = QColor(255, 255, 255, 30) if is_dark else QColor(0, 0, 0, 25)
        tick_major = QColor(255, 255, 255, 160) if is_dark else QColor(30, 41, 59, 180)
        tick_minor = QColor(255, 255, 255, 60) if is_dark else QColor(30, 41, 59, 70)
        text_col = QColor(241, 245, 249) if is_dark else QColor(15, 23, 42)
        hand_hour_col = QColor(241, 245, 249) if is_dark else QColor(30, 41, 59)
        hand_min_col = QColor(203, 213, 225) if is_dark else QColor(71, 85, 105)

        # 1. Outer dial circle (frosted plate)
        painter.setPen(QPen(dial_border, 1.5))
        painter.setBrush(QBrush(bg_col))
        painter.drawEllipse(QPointF(center_x, center_y), radius, radius)

        # 2. Tick marks (60 ticks: 12 major, 48 minor)
        for i in range(60):
            angle_rad = math.radians(i * 6 - 90)
            is_hour_tick = (i % 5 == 0)

            tick_len = radius * 0.10 if is_hour_tick else radius * 0.05
            p_outer = QPointF(
                center_x + (radius - 4) * math.cos(angle_rad),
                center_y + (radius - 4) * math.sin(angle_rad),
            )
            p_inner = QPointF(
                center_x + (radius - 4 - tick_len) * math.cos(angle_rad),
                center_y + (radius - 4 - tick_len) * math.sin(angle_rad),
            )

            pen = QPen(tick_major if is_hour_tick else tick_minor, 2.0 if is_hour_tick else 1.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(p_outer, p_inner)

        # 3. Hour numbers (12, 3, 6, 9)
        num_font = QFont("Inter", int(max(9, radius * 0.12)), QFont.Bold)
        painter.setFont(num_font)
        painter.setPen(text_col)

        numerals = [(12, -90), (3, 0), (6, 90), (9, 180)]
        for num, angle_deg in numerals:
            rad = math.radians(angle_deg)
            num_r = radius * 0.72
            nx = center_x + num_r * math.cos(rad)
            ny = center_y + num_r * math.sin(rad)
            text_rect = QRectF(nx - 14, ny - 10, 28, 20)
            painter.drawText(text_rect, Qt.AlignCenter, str(num))

        # Current Time calculations
        now = datetime.now()
        sec_frac = now.second + (now.microsecond / 1_000_000.0)
        min_frac = now.minute + (sec_frac / 60.0)
        hour_frac = (now.hour % 12) + (min_frac / 60.0)

        # 4. Hour Hand
        hour_angle = math.radians(hour_frac * 30 - 90)
        hour_len = radius * 0.48
        h_end = QPointF(center_x + hour_len * math.cos(hour_angle), center_y + hour_len * math.sin(hour_angle))
        h_pen = QPen(hand_hour_col, max(3.5, radius * 0.045), Qt.SolidLine, Qt.RoundCap)
        painter.setPen(h_pen)
        painter.drawLine(QPointF(center_x, center_y), h_end)

        # 5. Minute Hand
        min_angle = math.radians(min_frac * 6 - 90)
        min_len = radius * 0.70
        m_end = QPointF(center_x + min_len * math.cos(min_angle), center_y + min_len * math.sin(min_angle))
        m_pen = QPen(hand_min_col, max(2.5, radius * 0.03), Qt.SolidLine, Qt.RoundCap)
        painter.setPen(m_pen)
        painter.drawLine(QPointF(center_x, center_y), m_end)

        # 6. Second Hand (Sweeping needle with counterweight)
        sec_angle = math.radians(sec_frac * 6 - 90)
        sec_len = radius * 0.82
        sec_tail = radius * 0.16
        s_end = QPointF(center_x + sec_len * math.cos(sec_angle), center_y + sec_len * math.sin(sec_angle))
        s_tail = QPointF(center_x - sec_tail * math.cos(sec_angle), center_y - sec_tail * math.sin(sec_angle))

        s_pen = QPen(accent_col, 1.6, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(s_pen)
        painter.drawLine(s_tail, s_end)

        # 7. Center Hub Dot
        painter.setPen(Qt.NoPen)
        painter.setBrush(accent_col)
        painter.drawEllipse(QPointF(center_x, center_y), 4.5, 4.5)
        painter.setBrush(QColor(255, 255, 255))
        painter.drawEllipse(QPointF(center_x, center_y), 1.8, 1.8)


class DigitalClockWidget(QWidget):
    """
    Modern typography digital clock showing large hours, minutes, seconds,
    localized date, day of week, and timezone status.
    """

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("digitalClockWidget")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignCenter)

        # Large Digital Time Display (e.g. 14:28:45)
        self.lbl_time = QLabel()
        self.lbl_time.setAlignment(Qt.AlignCenter)
        self.lbl_time.setStyleSheet("""
            QLabel {
                font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
                font-size: 42px;
                font-weight: 800;
                color: #f8fafc;
                letter-spacing: 1px;
                background: transparent;
            }
        """)
        layout.addWidget(self.lbl_time)

        # Full Localized Date (e.g. Cumartesi, 10 Ekim 2026)
        self.lbl_date = QLabel()
        self.lbl_date.setAlignment(Qt.AlignCenter)
        self.lbl_date.setStyleSheet("""
            QLabel {
                font-family: 'Inter', 'Segoe UI', sans-serif;
                font-size: 13.5px;
                font-weight: 500;
                color: #94a3b8;
                background: transparent;
            }
        """)
        layout.addWidget(self.lbl_date)

        # Timezone / Location Badge
        self.lbl_tz = QLabel()
        self.lbl_tz.setAlignment(Qt.AlignCenter)
        self.lbl_tz.setStyleSheet("""
            QLabel {
                font-size: 11px;
                font-weight: 600;
                color: #38bdf8;
                background: rgba(56, 189, 248, 0.12);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 9px;
                padding: 2px 10px;
                margin-top: 4px;
            }
        """)
        layout.addWidget(self.lbl_tz, 0, Qt.AlignCenter)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_time)
        self._timer.start(500)
        self._refresh_time()

    def _refresh_time(self):
        now = datetime.now()
        self.lbl_time.setText(now.strftime("%H:%M:%S"))

        # Formatted localized date
        try:
            date_str = format_localized_date(now, fmt="%A, %d %B %Y")
        except Exception:
            date_str = now.strftime("%A, %d %B %Y")
        self.lbl_date.setText(date_str)

        # Local UTC offset
        try:
            tz_offset = now.astimezone().utcoffset()
            offset_hours = int(round(tz_offset.total_seconds() / 3600.0)) if tz_offset else 0
            sign = "+" if offset_hours >= 0 else ""
            self.lbl_tz.setText(f"{_('Local Time')} (UTC{sign}{offset_hours})")
        except Exception:
            self.lbl_tz.setText(_("Local Time"))

    def retranslate_ui(self):
        self._refresh_time()
