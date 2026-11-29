# -*- coding: utf-8 -*-
"""
Step 4 View: Timezone & Region Selection
Built 100% with Vitre UI components (VitreWorldClockBand, VitreCard,
VitreLayout.horizontal / vertical, VitreIcon, VitreText, VitreOptionList).
"""

from typing import Optional, Tuple
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
    VitreOptionList,
    VitreWorldClockBand,
)
from src.vitre_installer.core.models import InstallConfig, SUPPORTED_TIMEZONES, current_utc_offset


class TimezoneStep(QWidget):
    """Step 4: Region and Timezone configuration."""
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self._regions = sorted(list({tz.region for tz in SUPPORTED_TIMEZONES}))
        self._init_ui()
        self._populate_regions()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=14, margins=(24, 16, 24, 12))

        # 1. Visual 24-Meridian World Timezone Band
        selected_tz = next((tz for tz in SUPPORTED_TIMEZONES if tz.tz_id == self.cfg.timezone), None)
        self.tz_band = VitreWorldClockBand(
            tz_id=self.cfg.timezone,
            utc_offset=current_utc_offset(
                self.cfg.timezone,
                selected_tz.utc_offset if selected_tz else "UTC+00:00",
            ),
            parent=self,
            id="installer_timezone_band",
        )
        root.add_widget(self.tz_band, 0)

        # 2. Two-column Region & City Selector
        cols = VitreLayout.horizontal(spacing=16)

        # Left Card: Region / Continent
        reg_card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=8,
            id="installer_region_card",
        )
        reg_hdr = VitreLayout.horizontal(spacing=8)
        reg_hdr.add_widget(VitreIcon(icon="globe", size=18, variant="accent", parent=reg_card))
        self.reg_title_lbl = VitreText(
            _("Region / Continent"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=reg_card,
        )
        reg_hdr.add_widget(self.reg_title_lbl, 1)
        reg_card.add_layout(reg_hdr)

        self.region_list = VitreOptionList(parent=reg_card, id="installer_region_list")
        self.region_list.current_changed.connect(self._on_region_changed)
        reg_card.add_widget(self.region_list, 1)
        cols.add_widget(reg_card, 1)

        # Right Card: City / Timezone
        city_card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=8,
            id="installer_city_card",
        )
        city_hdr = VitreLayout.horizontal(spacing=8)
        city_hdr.add_widget(VitreIcon(icon="clock", size=18, variant="accent", parent=city_card))
        self.city_title_lbl = VitreText(
            _("City / Timezone"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=city_card,
        )
        city_hdr.add_widget(self.city_title_lbl, 1)
        city_card.add_layout(city_hdr)

        self.city_list = VitreOptionList(parent=city_card, id="installer_city_list")
        self.city_list.current_changed.connect(self._on_city_changed)
        city_card.add_widget(self.city_list, 1)
        cols.add_widget(city_card, 1)

        root.add_layout(cols, 1)

    def _populate_regions(self):
        self.region_list.clear_options()
        sel_row = 0
        for idx, reg in enumerate(self._regions):
            self.region_list.add_option(reg, reg)
            if reg == self.cfg.region:
                sel_row = idx
        self.region_list.set_current_index(sel_row, emit_signal=True)

    def _on_region_changed(self, row: int, _data=None):
        if row < 0 or row >= len(self._regions):
            return
        region = self._regions[row]
        self.cfg.region = region
        self.city_list.clear_options()
        cities = [tz for tz in SUPPORTED_TIMEZONES if tz.region == region]
        sel_city_row = 0
        for idx, tz in enumerate(cities):
            offset = current_utc_offset(tz.tz_id, tz.utc_offset)
            self.city_list.add_option(f"{tz.city.replace('_', ' ')}  ({offset})", tz)
            if tz.tz_id == self.cfg.timezone or tz.city == self.cfg.city:
                sel_city_row = idx
        if cities:
            self.city_list.set_current_index(sel_city_row, emit_signal=True)

    def _on_city_changed(self, row: int, tz=None):
        if tz is None:
            tz = self.city_list.current_data()
        if tz:
            offset = current_utc_offset(tz.tz_id, tz.utc_offset)
            self.cfg.timezone = tz.tz_id
            self.cfg.city = tz.city
            self.tz_band.set_timezone(tz.tz_id, offset)
            self.validity_changed.emit(True, f"{_('Timezone')}: {tz.tz_id} ({offset})")

    def sync_from_config(self):
        for idx, reg in enumerate(self._regions):
            if reg == self.cfg.region:
                self.region_list.set_current_index(idx, emit_signal=True)
                break

    def is_valid(self) -> Tuple[bool, str]:
        return True, f"{_('Timezone')}: {self.cfg.timezone}"

    def retranslate_ui(self):
        self.reg_title_lbl.setText(_("Region / Continent"))
        self.city_title_lbl.setText(_("City / Timezone"))


__all__ = ["TimezoneStep"]
