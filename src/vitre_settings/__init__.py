# -*- coding: utf-8 -*-
"""
Artan Linux Control Center & Settings Application Package (Native Qt6 / PySide6)
Powered by standard Vitre UI architecture, hardware-accelerated frosted glass surfaces,
dynamic ID querying, and fluent reactive components.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget

from src.vitre_settings.core.constants import (
    APP_ID, APP_VERSION, APP_TITLE, ALL_TABS, TAB_HOME, TAB_APPS, TAB_APPEARANCE,
    TAB_NETWORK, TAB_SOUND, TAB_DISPLAY, TAB_POWER, TAB_STORAGE, TAB_ABOUT
)
from src.vitre_settings.controllers import SettingsController
from src.vitre_settings.core.theme_helper import (
    get_theme_tokens, get_theme_mode, format_btn_text
)
from src.vitre_settings.app import SettingsApp
from src.vitre_settings.window import SettingsWindow
from src.vitre_settings.layouts.content_layout import SettingsContentWidget
from src.vitre_settings.layouts.sidebar import SettingsSidebar, SettingsNavItem


def create_settings_widget(
    start_tab: str = TAB_HOME,
    app_id: Optional[str] = None,
    parent: Optional[QWidget] = None,
    theme=None
) -> SettingsContentWidget:
    """Factory creating embedded SettingsContentWidget for embedding in Vitre Shell or custom views."""
    return SettingsContentWidget(
        start_tab=start_tab,
        app_id=app_id,
        parent=parent,
        theme=theme
    )


__version__ = APP_VERSION
__app_id__ = APP_ID

__all__ = [
    # Core Application & Controllers
    "SettingsApp",
    "SettingsWindow",
    "SettingsController",
    "SettingsContentWidget",
    "SettingsSidebar",
    "SettingsNavItem",
    "create_settings_widget",
    "get_theme_tokens",
    "get_theme_mode",
    "format_btn_text",
    # Constants
    "APP_ID",
    "APP_VERSION",
    "APP_TITLE",
    "ALL_TABS",
    "TAB_HOME",
    "TAB_APPS",
    "TAB_APPEARANCE",
    "TAB_NETWORK",
    "TAB_SOUND",
    "TAB_DISPLAY",
    "TAB_POWER",
    "TAB_STORAGE",
    "TAB_ABOUT",
    "__version__",
    "__app_id__",
]
