# -*- coding: utf-8 -*-
"""
Vitre UI - VitreWorldClockBand (src/vitre_ui/controls/timezone_band.py)
Visual 24-meridian UTC timezone band & live digital clock control.
"""

import datetime
from typing import Optional
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath
from PySide6.QtWidgets import QWidget

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette


class VitreWorldClockBand(QWidget, VitreElementMixin):
    """
    Visual 24-meridian UTC timezone band with live ticking local digital clock.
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
        self.setFixedHeight(max(60, int(height)))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(1000)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_timezone(self, tz_id: str, utc_offset: str):
        """Updates the active timezone ID and UTC offset string."""
        self._tz_id = tz_id
        self._utc_offset = utc_offset
        self.update()
        return self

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

        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        bg = QColor(11, 17, 30, 170) if pal.is_dark else QColor(241, 245, 249, 210)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 85), 1.0))
        painter.drawPath(path)

        w = r.width()
        h = r.height()
        offset_num = 3
        try:
            s = self._utc_offset.replace("UTC", "").split(":")[0]
            offset_num = int(s)
        except Exception:
            offset_num = 0

        active_idx = max(0, min(23, offset_num + 12))
        bar_w = (w - 40) / 24.0
        for i in range(24):
            bx = 20 + i * bar_w
            if i == active_idx:
                painter.setBrush(QBrush(QColor(acc.red(), acc.green(), acc.blue(), 75)))
                painter.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 220), 1.5))
                painter.drawRoundedRect(int(bx), 10, max(6, int(bar_w - 3)), h - 20, 4, 4)
            else:
                idle_col = QColor(255, 255, 255, 14) if pal.is_dark else QColor(0, 0, 0, 16)
                painter.setBrush(QBrush(idle_col))
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(int(bx), 18, max(4, int(bar_w - 4)), h - 36, 3, 3)

        painter.setPen(Colors.to_qcolor(pal.text_primary))
        f = painter.font()
        f.setPointSize(11)
        f.setBold(True)
        painter.setFont(f)
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        painter.drawText(
            r.adjusted(20, 0, -20, 0),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"{self._tz_id}  ({self._utc_offset})"
        )
        painter.setPen(acc)
        painter.drawText(
            r.adjusted(20, 0, -20, 0),
            Qt.AlignVCenter | Qt.AlignRight,
            now_str
        )
        painter.end()


__all__ = ["VitreWorldClockBand"]
