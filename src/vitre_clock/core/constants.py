# -*- coding: utf-8 -*-
"""
Vitre Clock - Architectural Constants and Enumerations
Centralizes layout metrics, application identifiers, tab keys, and presets.
"""

from src.vitre_shell.core.i18n import _

APP_ID = "vitre-clock"
APP_TITLE = _("Clock")
APP_VERSION = "1.0.0.202612"

# Window Geometry Metrics
DEFAULT_WIDTH = 440
DEFAULT_HEIGHT = 600
MIN_WIDTH = 380
MIN_HEIGHT = 520

# Navigation Tab Keys
TAB_CLOCK = "clock"
TAB_ALARM = "alarm"
TAB_STOPWATCH = "stopwatch"
TAB_TIMER = "timer"

ALL_TABS = [TAB_CLOCK, TAB_ALARM, TAB_STOPWATCH, TAB_TIMER]

# Clock Display Modes
MODE_BOTH = "both"
MODE_ANALOG = "analog"
MODE_DIGITAL = "digital"

ALL_CLOCK_MODES = [MODE_BOTH, MODE_ANALOG, MODE_DIGITAL]

# Timer Presets: (Label, DurationInSeconds)
TIMER_PRESETS = [
    ("1 dk", 60),
    ("3 dk", 180),
    ("5 dk", 300),
    ("10 dk", 600),
    ("15 dk", 900),
    ("25 dk", 1500),  # Pomodoro
    ("30 dk", 1800),
    ("1 saat", 3600),
]
