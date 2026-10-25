# -*- coding: utf-8 -*-
"""
Vitre Clock - World City Card Item Widget (WorldCityCard)
Displays international city time, day/night emoji, relative difference, and removal control.
"""

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel

from src.vitre_ui import VitreCard, VitreButton, VitreTheme, VitrePalette
from src.vitre_clock.data.models.world_city import WorldCity


class WorldCityCard(VitreCard):
    """Card representing a single world city in the World Clock list."""

    removed = Signal(str)  # (city_id: str)

    def __init__(self, city: WorldCity, theme=None, time_format: str = "24h", parent: Optional[QWidget] = None):
        self.city = city
        self._time_format = time_format
        super().__init__(parent=parent, hoverable=True, radius=10.0, theme=theme)
        self.setObjectName("worldCityCard")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        # 1. Left Information: City Icon, Name & Country with relative diff
        left_box = QVBoxLayout()
        left_box.setSpacing(2)

        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        lbl_icon = QLabel(city.icon, self)
        lbl_icon.setStyleSheet("font-size: 14px; background: transparent;")
        name_row.addWidget(lbl_icon)

        self.lbl_name = QLabel(city.name, self)
        name_row.addWidget(self.lbl_name)
        name_row.addStretch(1)
        left_box.addLayout(name_row)

        self.lbl_sub = QLabel(f"{city.country}  ·  {city.get_diff_str()}", self)
        left_box.addWidget(self.lbl_sub)
        layout.addLayout(left_box, 1)

        # 2. Right Information: Day/Night indicator, Time, Remove Button
        right_box = QHBoxLayout()
        right_box.setSpacing(8)

        self.lbl_dn = QLabel("☀️", self)
        self.lbl_dn.setStyleSheet("font-size: 15px; background: transparent;")
        right_box.addWidget(self.lbl_dn)

        self.lbl_time = QLabel("00:00", self)
        right_box.addWidget(self.lbl_time)

        # Remove button
        self.btn_del = VitreButton(parent=self, variant="ghost", size="icon")
        self.btn_del.setFixedSize(24, 24)
        self.btn_del.set_icon_name("window_close", 10)
        self.btn_del.clicked.connect(lambda: self.removed.emit(self.city.id))
        right_box.addWidget(self.btn_del)

        layout.addLayout(right_box)

        self._refresh()

    def set_time_format(self, time_format: str):
        self._time_format = time_format
        self._refresh()

    def _refresh(self):
        if not hasattr(self, "city") or not hasattr(self, "lbl_time"):
            return
        pal = getattr(self, "_palette", VitreTheme.current())
        city_time = self.city.get_time()
        fmt = "%I:%M %p" if getattr(self, "_time_format", "24h") == "12h" else "%H:%M"
        self.lbl_time.setText(city_time.strftime(fmt))

        h = city_time.hour
        is_day = (6 <= h < 19)
        self.lbl_dn.setText("☀️" if is_day else "🌙")
        self.lbl_sub.setText(f"{self.city.country}  ·  {self.city.get_diff_str()}")

        self.lbl_name.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {pal.text_primary}; background: transparent;")
        self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {pal.text_secondary}; background: transparent;")
        self.lbl_time.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {pal.accent}; font-family: 'Inter', monospace; background: transparent;")

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        self._refresh()


__all__ = ["WorldCityCard"]
