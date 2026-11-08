# -*- coding: utf-8 -*-
"""
Vitre Settings - Layouts & Presentation Components
Contains structural views, acrylic sidebar navigation, frosted setting cards,
switches, dropdowns, and interactive canvas components.
"""

from .content_layout import SettingsContentWidget
from .sidebar import SettingsSidebar, SettingsNavItem
from .cards import SettingCard, SettingRow, StatusBadge, NavCard
from .switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_ui.controls.selectbox import (
    VitreSelectBox, VitreDropDown, VitreComboDelegate, VitreComboBox
)
from .display_canvas import DisplayArrangementCanvas
from .battery_graph import BatteryHistoryGraph
from .vu_meter import LiveVuMeter
from .visual_keyboard import VisualKeyboardWidget
from src.vitre_ui.controls.slider import VitreSlider

__all__ = [
    # Main Content & Sidebar
    "SettingsContentWidget",
    "SettingsSidebar",
    "SettingsNavItem",
    # Cards & Rows
    "SettingCard",
    "SettingRow",
    "StatusBadge",
    "NavCard",
    # Controls & Switches
    "ToggleSwitch",
    "SegmentedButtonGroup",
    "VitreSelectBox",
    "VitreDropDown",
    "VitreComboDelegate",
    "VitreComboBox",
    "VitreSlider",
    # Visual Diagrams & Meters
    "DisplayArrangementCanvas",
    "BatteryHistoryGraph",
    "LiveVuMeter",
    "VisualKeyboardWidget",
]
