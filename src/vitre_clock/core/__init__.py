# -*- coding: utf-8 -*-
"""
Vitre Clock - Core Package
Exports architectural constants and utility functions.
"""

from .constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
    MIN_WIDTH,
    MIN_HEIGHT,
    TAB_CLOCK,
    TAB_ALARM,
    TAB_STOPWATCH,
    TAB_TIMER,
    ALL_TABS,
    MODE_BOTH,
    MODE_ANALOG,
    MODE_DIGITAL,
    ALL_CLOCK_MODES,
    TIMER_PRESETS,
)
from .time_utils import (
    format_ms,
    get_local_utc_offset,
    get_city_time,
    get_relative_time_diff,
    format_clock_date,
)

__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "MIN_WIDTH",
    "MIN_HEIGHT",
    "TAB_CLOCK",
    "TAB_ALARM",
    "TAB_STOPWATCH",
    "TAB_TIMER",
    "ALL_TABS",
    "MODE_BOTH",
    "MODE_ANALOG",
    "MODE_DIGITAL",
    "ALL_CLOCK_MODES",
    "TIMER_PRESETS",
    "format_ms",
    "get_local_utc_offset",
    "get_city_time",
    "get_relative_time_diff",
    "format_clock_date",
]
