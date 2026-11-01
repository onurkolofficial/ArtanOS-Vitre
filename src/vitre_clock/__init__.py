# -*- coding: utf-8 -*-
"""
Vitre Clock (vitre-clock) - Modern System Clock & Timer Suite
Part of the ArtanOS Vitre Desktop Environment.
Provides World Clock, Alarms, Stopwatch, and Countdown Timer.
"""

from .app import VitreClockApp
from .window import (
    VitreClockWindow,
    ClockMainView,
    ClockContentWidget,
    create_clock_widget,
)

__version__ = "1.0.0.202611"

__all__ = [
    "VitreClockApp",
    "VitreClockWindow",
    "ClockMainView",
    "ClockContentWidget",
    "create_clock_widget",
    "__version__",
]
