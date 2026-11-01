# -*- coding: utf-8 -*-
"""
Vitre Clock - Digital Clock Display Widget (DigitalClockWidget)
Modern typography digital clock displaying large hours, minutes, seconds,
localized date, day of the week, and timezone indicator.
"""

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui import VitreLayout, VitreText
from src.vitre_clock.core.time_utils import format_clock_date, get_local_utc_offset


class DigitalClockWidget(QWidget):
    """
    Modern typography digital clock showing large hours, minutes, seconds,
    localized date, day of week, and timezone status.
    """

    def __init__(self, theme=None, time_format: str = "24h", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self._time_format = time_format
        self.setObjectName("digitalClockWidget")

        layout = VitreLayout.vertical(self, spacing=4, margins=(10, 8, 10, 8))
        layout.setAlignment(Qt.AlignCenter)

        # Large Digital Time Display
        self.lbl_time = VitreText("", parent=self)
        self.lbl_time.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_time)

        # Full Localized Date
        self.lbl_date = VitreText("", parent=self)
        self.lbl_date.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_date)

        # Timezone / Location Badge
        self.lbl_tz = VitreText("", parent=self)
        self.lbl_tz.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_tz, 0, Qt.AlignCenter)

        self._palette: VitrePalette = VitreTheme.current()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self.apply_palette)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresh_time)
        self._timer.start()
        self._refresh_time()

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        accent = palette.accent
        text_col = palette.text_primary
        sub_col = palette.text_secondary

        self.lbl_time.setStyleSheet(f"""
            QLabel {{
                font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
                font-size: 38px;
                font-weight: 800;
                color: {text_col};
                letter-spacing: 1px;
                background: transparent;
            }}
        """)
        self.lbl_date.setStyleSheet(f"""
            QLabel {{
                font-family: 'Inter', 'Segoe UI', sans-serif;
                font-size: 13px;
                font-weight: 500;
                color: {sub_col};
                background: transparent;
            }}
        """)
        self.lbl_tz.setStyleSheet(f"""
            QLabel {{
                font-size: 11px;
                font-weight: 600;
                color: {accent};
                background: rgba(56, 189, 248, 0.12);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 9px;
                padding: 2px 10px;
                margin-top: 4px;
            }}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_time_format(self, time_format: str):
        self._time_format = time_format
        self._refresh_time()

    def _refresh_time(self):
        now = datetime.now()
        fmt = "%I:%M:%S %p" if getattr(self, "_time_format", "24h") == "12h" else "%H:%M:%S"
        self.lbl_time.setText(now.strftime(fmt))
        self.lbl_date.setText(format_clock_date(now))

        offset_hours = int(round(get_local_utc_offset()))
        sign = "+" if offset_hours >= 0 else ""
        self.lbl_tz.setText(f"{_('Local Time')} (UTC{sign}{offset_hours})")

    def retranslate_ui(self):
        self._refresh_time()


__all__ = ["DigitalClockWidget"]
