# -*- coding: utf-8 -*-
"""
Vitre UI - VitreWorldClockBand (src/vitre_ui/controls/timezone_band.py)
Compact timezone header with a live digital clock and a clean 24-meridian axis.
"""

import datetime
from typing import Optional, Tuple

from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath
from PySide6.QtWidgets import QWidget

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover - Python < 3.9
    ZoneInfo = None


class VitreWorldClockBand(QWidget, VitreElementMixin):
    """
    Compact timezone header showing the selected zone and a live local clock.
    A thin 24-meridian axis at the bottom marks the active UTC offset without
    covering the text labels.
    Supports unique ID registration and querying via VitreWorldClockBand.getId("element_id").
    """

    def __init__(
        self,
        tz_id: str = "Europe/Istanbul",
        utc_offset: str = "UTC+03:00",
        height: int = 86,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._tz_id = tz_id
        self._utc_offset = utc_offset
        self._zone = self._load_zone(tz_id)
        self.setFixedHeight(max(60, int(height)))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(1000)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    # -------------------------------------------------------------------------
    # Timezone helpers
    # -------------------------------------------------------------------------
    @staticmethod
    def _load_zone(tz_id: str):
        if ZoneInfo is None or not tz_id:
            return None
        try:
            return ZoneInfo(tz_id)
        except Exception:
            return None

    @staticmethod
    def _parse_offset(utc_offset: str) -> datetime.timedelta:
        """Parses strings such as 'UTC+03:00' or 'UTC-05:00' as a fallback."""
        raw = (utc_offset or "").strip().upper().replace("UTC", "").strip()
        if not raw:
            return datetime.timedelta(0)
        sign = -1 if raw.startswith("-") else 1
        raw = raw.lstrip("+-")
        try:
            parts = raw.split(":")
            hours = int(parts[0]) if parts else 0
            minutes = int(parts[1]) if len(parts) > 1 else 0
            return sign * datetime.timedelta(hours=hours, minutes=minutes)
        except Exception:
            return datetime.timedelta(0)

    @staticmethod
    def _format_offset(delta: datetime.timedelta) -> Tuple[str, float]:
        signed_minutes = int(delta.total_seconds() // 60)
        sign = "+" if signed_minutes >= 0 else "-"
        total_minutes = abs(signed_minutes)
        hours, minutes = divmod(total_minutes, 60)
        return f"UTC{sign}{hours:02d}:{minutes:02d}", signed_minutes / 60.0

    def _current_time(self) -> Tuple[datetime.datetime, str, float]:
        """Returns the current time in the selected zone, its offset label and hours."""
        if self._zone is not None:
            now = datetime.datetime.now(self._zone)
            delta = now.utcoffset() or datetime.timedelta(0)
        else:
            delta = self._parse_offset(self._utc_offset)
            now = datetime.datetime.now(datetime.timezone.utc) + delta
        label, hours = self._format_offset(delta)
        return now, label, hours

    def set_timezone(self, tz_id: str, utc_offset: str):
        """Updates the active timezone and refreshes the clock immediately."""
        self._tz_id = tz_id
        self._utc_offset = utc_offset
        self._zone = self._load_zone(tz_id)
        self.update()
        return self

    # -------------------------------------------------------------------------
    # Theme & painting
    # -------------------------------------------------------------------------
    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        r = self.rect().adjusted(1, 1, -1, -1)
        pal = getattr(self, "_palette", VitreTheme.current())
        acc = Colors.to_qcolor(pal.accent)
        text_primary = Colors.to_qcolor(pal.text_primary)
        text_secondary = Colors.to_qcolor(pal.text_secondary)

        # Frosted card background
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        bg = QColor(11, 17, 30, 170) if pal.is_dark else QColor(241, 245, 249, 210)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 85), 1.0))
        painter.drawPath(path)

        now, offset_label, offset_hours = self._current_time()
        w = float(r.width())

        # Left: timezone name and current UTC offset
        left_rect = QRectF(r.left() + 20, r.top() + 12, w - 200, 24)
        f = painter.font()
        f.setPointSize(11)
        f.setBold(True)
        painter.setFont(f)
        painter.setPen(text_primary)
        zone_text = self._tz_id.replace("_", " ").replace("/", " / ")
        painter.drawText(left_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, zone_text)

        sub_rect = QRectF(r.left() + 20, r.top() + 36, w - 200, 18)
        f.setPointSize(8)
        f.setBold(False)
        painter.setFont(f)
        painter.setPen(text_secondary)
        painter.drawText(
            sub_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{offset_label}  •  {now.strftime('%d.%m.%Y')}",
        )

        # Right: live local time
        time_rect = QRectF(r.right() - 190, r.top() + 8, 170, 38)
        f.setPointSize(20)
        f.setBold(True)
        painter.setFont(f)
        painter.setPen(acc)
        painter.drawText(
            time_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            now.strftime("%H:%M:%S"),
        )

        # Bottom: thin 24-meridian UTC axis (does not overlap the text)
        axis_y = float(r.bottom() - 13)
        axis_left = float(r.left() + 20)
        axis_right = float(r.right() - 20)
        axis_w = max(1.0, axis_right - axis_left)
        step = axis_w / 23.0

        idle_line = QColor(255, 255, 255, 22) if pal.is_dark else QColor(0, 0, 0, 24)
        painter.setPen(QPen(idle_line, 1.0))
        painter.drawLine(int(axis_left), int(axis_y), int(axis_right), int(axis_y))

        active_pos = max(0.0, min(23.0, offset_hours + 12.0))
        for i in range(24):
            x = axis_left + i * step
            is_major = (i % 6 == 0)
            alpha = 90 if is_major else 38
            painter.setPen(QPen(QColor(text_secondary.red(), text_secondary.green(), text_secondary.blue(), alpha), 1.0))
            tick_h = 4 if is_major else 2
            painter.drawLine(int(x), int(axis_y - tick_h), int(x), int(axis_y + tick_h))

        # Accent marker at the exact selected offset (supports half-hour zones).
        active_x = axis_left + active_pos * step
        painter.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 230), 3.0))
        painter.drawLine(int(active_x), int(axis_y - 5), int(active_x), int(axis_y + 5))
        painter.setBrush(QBrush(acc))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(active_x - 2.5, axis_y - 2.5, 5.0, 5.0))

        painter.end()


__all__ = ["VitreWorldClockBand"]
