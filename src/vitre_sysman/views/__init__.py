# -*- coding: utf-8 -*-
"""
Vitre System Manager - Views Subsystem
"""

from .main_view import SysmanMainView, SysmanContentWidget, create_sysman_widget
from .apps_view import ApplicationsView
from .processes_view import ProcessesView, NumericTableWidgetItem
from .system_view import SystemPerformanceView
from .services_view import ServicesView
from .startup_view import StartupView
from .settings_view import SysmanSettingsView

__all__ = [
    "SysmanMainView",
    "SysmanContentWidget",
    "create_sysman_widget",
    "ApplicationsView",
    "ProcessesView",
    "NumericTableWidgetItem",
    "SystemPerformanceView",
    "ServicesView",
    "StartupView",
    "SysmanSettingsView",
]

