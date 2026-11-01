# -*- coding: utf-8 -*-
"""
Artan Linux Control Center & Settings Application Package (Native Qt6 / PySide6)
"""

from src.vitre_settings.core.constants import APP_ID, APP_VERSION
from src.vitre_settings.app import SettingsApp
from src.vitre_settings.window import SettingsWindow

__version__ = APP_VERSION
__app_id__ = APP_ID

__all__ = [
    "SettingsApp",
    "SettingsWindow",
    "__version__",
    "__app_id__",
]
