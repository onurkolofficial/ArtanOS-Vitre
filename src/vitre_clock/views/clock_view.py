# -*- coding: utf-8 -*-
"""
Vitre Clock - Clock & World Clock View (ClockViewWidget)
Hosts the primary local analog/digital clock presentation, mode switcher,
and curated list of world cities.
"""

from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreSegmentedControl, VitreButton, VitreTheme, VitrePalette,
    apply_vitre_scrollbar_style, enable_drag_scroll
)
from src.vitre_clock.core.constants import MODE_BOTH, MODE_ANALOG, MODE_DIGITAL
from src.vitre_clock.controllers.clock_controller import ClockController
from src.vitre_clock.layouts.analog_clock import AnalogClockWidget
from src.vitre_clock.layouts.digital_clock import DigitalClockWidget
from src.vitre_clock.layouts.world_city_card import WorldCityCard
from src.vitre_clock.layouts.dialogs.add_city_dialog import AddCityDialog


class ClockViewWidget(QWidget):
    """Primary World Clock and Local Clock presentation screen."""

    def __init__(self, controller: ClockController, theme=None, time_format: str = "24h", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self._time_format = time_format
        self.setObjectName("clockViewWidget")

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect controller signals
        self.controller.display_mode_changed.connect(self._on_display_mode_changed)
        self.controller.world_cities_changed.connect(self._render_world_cards)

        # 10s tick timer to refresh world city cards time & day/night states
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(10000)
        self._refresh_timer.timeout.connect(self._refresh_world_cards)
        self._refresh_timer.start()

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        if hasattr(self, "lbl_world") and self.lbl_world:
            self.lbl_world.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {palette.text_primary}; background: transparent;")
        if hasattr(self, "div") and self.div:
            self.div.setStyleSheet(f"background: {palette.border}; max-height: 1px;")
        if hasattr(self, "digital_clock") and self.digital_clock:
            self.digital_clock.apply_palette(palette)
        if hasattr(self, "analog_clock") and self.analog_clock:
            self.analog_clock.apply_palette(palette)
        if hasattr(self, "mode_switcher") and self.mode_switcher:
            self.mode_switcher.apply_palette(palette)
        self._refresh_world_cards()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 10, 14, 10)
        root_layout.setSpacing(10)

        # 1. Mode Selector Segmented Pill: [Both | Analog | Digital]
        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.addStretch(1)

        self.mode_switcher = VitreSegmentedControl(
            parent=self,
            segments=[
                (MODE_BOTH, _("Both")),
                (MODE_ANALOG, _("Analog")),
                (MODE_DIGITAL, _("Digital")),
            ],
            default_key=self.controller.display_mode,
            radius=8.0,
            font_size=10,
            min_item_width=64,
            item_padding=8
        )
        self.mode_switcher.current_changed.connect(self.controller.set_display_mode)
        mode_row.addWidget(self.mode_switcher)
        mode_row.addStretch(1)
        root_layout.addLayout(mode_row)

        # 2. Primary Clock Container
        self.primary_container = QWidget(self)
        primary_layout = QVBoxLayout(self.primary_container)
        primary_layout.setContentsMargins(0, 0, 0, 0)
        primary_layout.setSpacing(6)
        primary_layout.setAlignment(Qt.AlignCenter)

        self.analog_clock = AnalogClockWidget(theme=self.theme, parent=self.primary_container)
        self.analog_clock.setFixedSize(180, 180)
        primary_layout.addWidget(self.analog_clock, 0, Qt.AlignCenter)

        self.digital_clock = DigitalClockWidget(
            theme=self.theme,
            time_format=getattr(self, "_time_format", "24h"),
            parent=self.primary_container
        )
        primary_layout.addWidget(self.digital_clock, 0, Qt.AlignCenter)

        root_layout.addWidget(self.primary_container, 0, Qt.AlignCenter)
        self._apply_display_mode(self.controller.display_mode)

        # 3. Divider Line
        self.div = QFrame(self)
        self.div.setFrameShape(QFrame.HLine)
        pal = getattr(self, "_palette", VitreTheme.current())
        self.div.setStyleSheet(f"background: {pal.border}; max-height: 1px;")
        root_layout.addWidget(self.div)

        # 4. World Clocks Header
        world_hdr = QHBoxLayout()
        world_hdr.setContentsMargins(2, 0, 2, 0)

        self.lbl_world = QLabel(_("World Clock"), self)
        world_hdr.addWidget(self.lbl_world)
        world_hdr.addStretch(1)

        self.btn_add_city = VitreButton("+ " + _("Add City"), parent=self, variant="secondary", size="sm")
        self.btn_add_city.clicked.connect(self._on_add_city)
        world_hdr.addWidget(self.btn_add_city)
        root_layout.addLayout(world_hdr)

        # 5. World Cities Scroll Area
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(self.scroll)
        enable_drag_scroll(self.scroll)

        self.scroll_content = QWidget(self.scroll)
        self.scroll_content.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.scroll_content)
        self.cards_layout.setContentsMargins(0, 2, 0, 2)
        self.cards_layout.setSpacing(6)
        self.scroll.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll, 1)

        self._render_world_cards()

    def _apply_display_mode(self, mode: str):
        if mode == MODE_BOTH:
            self.analog_clock.show()
            self.digital_clock.show()
        elif mode == MODE_ANALOG:
            self.analog_clock.show()
            self.digital_clock.hide()
        elif mode == MODE_DIGITAL:
            self.analog_clock.hide()
            self.digital_clock.show()

    def _on_display_mode_changed(self, mode: str):
        self._apply_display_mode(mode)
        if self.mode_switcher.current() != mode:
            self.mode_switcher.set_current(mode)

    def _render_world_cards(self, *args):
        # Clear existing cards
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.deleteLater()

        for city in self.controller.world_cities:
            card = WorldCityCard(
                city,
                theme=self.theme,
                time_format=getattr(self, "_time_format", "24h"),
                parent=self.scroll_content
            )
            card.removed.connect(self.controller.remove_city)
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch(1)

    def set_time_format(self, time_format: str):
        """Updates time format across digital clock and all world city cards."""
        self._time_format = time_format
        if hasattr(self, "digital_clock") and self.digital_clock:
            self.digital_clock.set_time_format(time_format)
        for i in range(self.cards_layout.count()):
            item = self.cards_layout.itemAt(i)
            if item and item.widget() and isinstance(item.widget(), WorldCityCard):
                item.widget().set_time_format(time_format)

    def _refresh_world_cards(self):
        for i in range(self.cards_layout.count()):
            item = self.cards_layout.itemAt(i)
            if item and item.widget() and isinstance(item.widget(), WorldCityCard):
                item.widget()._refresh()

    def _on_add_city(self):
        existing_ids = [c.id for c in self.controller.world_cities]
        dlg = AddCityDialog(existing_ids, theme=self.theme, parent=self)
        if dlg.exec() and dlg.selected_city:
            self.controller.add_city(dlg.selected_city)

    def retranslate_ui(self):
        self.lbl_world.setText(_("World Clock"))
        self.btn_add_city.setText("+ " + _("Add City"))
        self.digital_clock.retranslate_ui()
        self._refresh_world_cards()


__all__ = ["ClockViewWidget"]
