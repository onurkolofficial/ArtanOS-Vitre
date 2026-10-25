# -*- coding: utf-8 -*-
"""
Vitre Clock - Views Package
Exports the main screen, tab view widgets, and settings view.
"""

from .main_view import ClockMainView, ClockContentWidget
from .clock_view import ClockViewWidget
from .alarm_view import AlarmViewWidget
from .stopwatch_view import StopwatchViewWidget
from .timer_view import TimerViewWidget
from .settings_view import ClockSettingsView

__all__ = [
    "ClockMainView",
    "ClockContentWidget",
    "ClockViewWidget",
    "AlarmViewWidget",
    "StopwatchViewWidget",
    "TimerViewWidget",
    "ClockSettingsView",
]
