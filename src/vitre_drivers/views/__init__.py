# -*- coding: utf-8 -*-
"""
Vitre Drivers - Views Module
"""

from src.vitre_drivers.views.overview_view import OverviewView
from src.vitre_drivers.views.driver_list_view import DriverListView
from src.vitre_drivers.views.driver_detail_view import DriverDetailView
from src.vitre_drivers.views.gpu_view import GpuView
from src.vitre_drivers.views.gpu_settings_view import GpuSettingsWindow
from src.vitre_drivers.views.updater_view import UpdaterView
from src.vitre_drivers.views.main_window import VitreDriversWindow

__all__ = [
    "OverviewView",
    "DriverListView",
    "DriverDetailView",
    "GpuView",
    "GpuSettingsWindow",
    "UpdaterView",
    "VitreDriversWindow",
]

