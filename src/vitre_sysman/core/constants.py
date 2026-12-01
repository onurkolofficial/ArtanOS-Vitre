# -*- coding: utf-8 -*-
"""
Vitre System Manager - Constants & Configuration
"""

APP_ID = "vitre-sysman"
APP_VERSION = "1.0.0.202612"

TAB_APPS = "apps"
TAB_PROCESSES = "processes"
TAB_SYSTEM = "system"
TAB_SERVICES = "services"
TAB_STARTUP = "startup"
TAB_SETTINGS = "settings"

ALL_TABS = [
    TAB_APPS,
    TAB_PROCESSES,
    TAB_SYSTEM,
    TAB_SERVICES,
    TAB_STARTUP,
    TAB_SETTINGS,
]

VALID_INTERVALS = [1.0, 3.0, 5.0, 10.0]
DEFAULT_INTERVAL = 1.0

COLOR_CPU = "#38bdf8"
COLOR_RAM = "#10b981"
COLOR_GPU = "#a855f7"
COLOR_DISK = "#f59e0b"
COLOR_DANGER = "#ef4444"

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
]

