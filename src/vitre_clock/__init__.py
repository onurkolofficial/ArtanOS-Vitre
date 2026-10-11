# -*- coding: utf-8 -*-
"""
Vitre Clock (vitre-clock) - Modern System Clock & Timer Suite
Part of the ArtanOS Vitre Desktop Environment.
Provides World Clock, Alarms, Stopwatch, and Timer.
"""

from .window import VitreClockWindow, ClockContentWidget, create_clock_widget

__version__ = "1.0.0.202610"

__all__ = ["VitreClockWindow", "ClockContentWidget", "create_clock_widget"]

