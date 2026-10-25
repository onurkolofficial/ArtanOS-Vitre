# -*- coding: utf-8 -*-
"""
Vitre Clock - Widgets Subsystem
Exports visual component building blocks for the clock application.
"""

from .analog_clock import AnalogClockWidget
from .digital_clock import DigitalClockWidget
from .stopwatch_ring import StopwatchRingWidget
from .timer_ring import TimerRingWidget
from .alarm_card import AlarmCard
from .world_city_card import WorldCityCard
from .dialogs import AddCityDialog, AlarmEditDialog

__all__ = [
    "AnalogClockWidget",
    "DigitalClockWidget",
    "StopwatchRingWidget",
    "TimerRingWidget",
    "AlarmCard",
    "WorldCityCard",
    "AddCityDialog",
    "AlarmEditDialog",
]
