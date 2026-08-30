"""
Reusable native widgets for LinOS Settings application
"""

from .switches import ToggleSwitch, SegmentedButtonGroup
from .cards import SettingCard, SettingRow, StatusBadge, NavCard
from .display_canvas import DisplayArrangementCanvas
from .battery_graph import BatteryHistoryGraph
from .vu_meter import LiveVuMeter
from .visual_keyboard import VisualKeyboardWidget
from .dropdown import QLinOSDropDown, LinOSSelectBox, LinOSComboBox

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
    "QLinOSDropDown",
    "LinOSSelectBox",
    "LinOSComboBox",
]
