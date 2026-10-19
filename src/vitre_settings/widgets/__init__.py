"""
Reusable native widgets for Vitre Settings application
"""

from .switches import ToggleSwitch, SegmentedButtonGroup
from .cards import SettingCard, SettingRow, StatusBadge, NavCard
from .display_canvas import DisplayArrangementCanvas
from .battery_graph import BatteryHistoryGraph
from .vu_meter import LiveVuMeter
from .visual_keyboard import VisualKeyboardWidget
from .dropdown import VitreSelectBox, VitreDropDown, VitreSelectBox, VitreComboBox
from src.vitre_ui.controls.slider import VitreSlider, VitreSlider

__all__ = [
    "ToggleSwitch",
    "SegmentedButtonGroup",
    "SettingCard",
    "SettingRow",
    "StatusBadge",
    "NavCard",
    "DisplayArrangementCanvas",
    "BatteryHistoryGraph",
    "LiveVuMeter",
    "VisualKeyboardWidget",
    "VitreSelectBox",
    "VitreDropDown",
    "VitreSelectBox",
    "VitreComboBox",
    "VitreSlider",
    "VitreSlider",
]
