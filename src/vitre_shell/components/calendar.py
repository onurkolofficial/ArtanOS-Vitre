# -*- coding: utf-8 -*-
"""
Calendar Flyout for Vitre Desktop Environment.
Integrated with Vitre UI Dialogs & Surfaces Subsystem.
"""
from typing import Optional
from PySide6.QtWidgets import QWidget
from src.vitre_ui.dialogs.calendar import (
    VitreCalendarFlyout,
    CALENDAR_MONTHS,
    CALENDAR_DAYS,
    CALENDAR_SHORT_WEEKDAYS,
    VIEW_DAYS,
    VIEW_MONTHS,
    VIEW_YEARS,
)


class CalendarFlyout(VitreCalendarFlyout):
    """
    Calendar Flyout for Vitre Desktop Environment.
    Subclasses VitreCalendarFlyout (Vitre UI) for hardware-accelerated frosted glass,
    theme reactivity, and interactive agenda navigation.
    """
    def __init__(self, theme=None, parent: Optional[QWidget] = None, **kwargs):
        super().__init__(theme=theme, parent=parent, **kwargs)


__all__ = [
    "CalendarFlyout",
    "VitreCalendarFlyout",
    "CALENDAR_MONTHS",
    "CALENDAR_DAYS",
    "CALENDAR_SHORT_WEEKDAYS",
    "VIEW_DAYS",
    "VIEW_MONTHS",
    "VIEW_YEARS",
]
