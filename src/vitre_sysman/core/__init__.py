# -*- coding: utf-8 -*-
"""
Vitre System Manager - Core Subsystem
Hardware telemetry collection, process monitoring, XDG autostart management, and constants.
"""

from .constants import (
    APP_ID,
    APP_VERSION,
    TAB_APPS,
    TAB_PROCESSES,
    TAB_SYSTEM,
    TAB_SERVICES,
    TAB_STARTUP,
    TAB_SETTINGS,
    ALL_TABS,
    VALID_INTERVALS,
    DEFAULT_INTERVAL,
    COLOR_CPU,
    COLOR_RAM,
    COLOR_GPU,
    COLOR_DISK,
    COLOR_DANGER,
)
from .collector import SystemMetricsCollector
from .autostart import (
    list_entries as list_autostart_entries,
    set_enabled as set_autostart_enabled,
    is_enabled as is_autostart_enabled,
)

__all__ = [
    "APP_ID",
    "APP_VERSION",
    "TAB_APPS",
    "TAB_PROCESSES",
    "TAB_SYSTEM",
    "TAB_SERVICES",
    "TAB_STARTUP",
    "TAB_SETTINGS",
    "ALL_TABS",
    "VALID_INTERVALS",
    "DEFAULT_INTERVAL",
    "COLOR_CPU",
    "COLOR_RAM",
    "COLOR_GPU",
    "COLOR_DISK",
    "COLOR_DANGER",
    "SystemMetricsCollector",
    "list_autostart_entries",
    "set_autostart_enabled",
    "is_autostart_enabled",
]

