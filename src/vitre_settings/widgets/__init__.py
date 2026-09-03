"""
Reusable native widgets for Vitre Settings application
"""

from .switches import ToggleSwitch, SegmentedButtonGroup
from .cards import SettingCard, SettingRow, StatusBadge, NavCard
from .display_canvas import DisplayArrangementCanvas
from .battery_graph import BatteryHistoryGraph
from .vu_meter import LiveVuMeter
from .visual_keyboard import VisualKeyboardWidget
from .dropdown import QVitreSelectBox, QVitreDropDown, VitreSelectBox, VitreComboBox
from src.vitre_shell.qvitre.slider import QVitreSlider, VitreSlider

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
    "QVitreSelectBox",
    "QVitreDropDown",
    "VitreSelectBox",
    "VitreComboBox",
    "QVitreSlider",
    "VitreSlider",
]
