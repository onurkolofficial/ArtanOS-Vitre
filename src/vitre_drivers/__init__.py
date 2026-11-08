# -*- coding: utf-8 -*-
"""
Vitre Drivers (vitre-drivers) - Driver Manager Package
Artan OS Vitre UI Native Application
"""

__version__ = "1.0.0.202611"
__app_id__ = "vitre-drivers"

from src.vitre_drivers.views.main_window import (
    VitreDriversWindow,
    DriversContentWidget,
    create_drivers_widget,
)
from src.vitre_drivers.controllers.drivers_controller import DriversController

__all__ = [
    "VitreDriversWindow",
    "DriversContentWidget",
    "create_drivers_widget",
    "DriversController",
]
