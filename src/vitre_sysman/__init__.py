# -*- coding: utf-8 -*-
"""
Vitre System Manager (vitre-sysman) - Package Exports
Hardware performance monitor and process manager conforming to Vitre UI architecture.
"""

from .core.constants import APP_ID, APP_VERSION
from .core.collector import SystemMetricsCollector
from .app import VitreSysmanApp
from .window import VitreSysmanWindow, SysmanContentWidget, SysmanMainView, create_sysman_widget
from .dialogs import SysmanConfirmDialog, SysmanAboutDialog

__version__ = APP_VERSION

__all__ = [
    "APP_ID",
    "APP_VERSION",
    "VitreSysmanApp",
    "VitreSysmanWindow",
    "SysmanMainView",
    "SysmanContentWidget",
    "create_sysman_widget",
    "SystemMetricsCollector",
    "SysmanConfirmDialog",
    "SysmanAboutDialog",
]
