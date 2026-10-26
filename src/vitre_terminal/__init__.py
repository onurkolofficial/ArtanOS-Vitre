# -*- coding: utf-8 -*-
"""
Artan Linux Native Terminal Application (vitre-terminal)
A modern, tabbed, customizable PySide6 terminal emulator for Artan Linux (Vitre DE).
Clean Modular Architecture: core, data, controllers, views, widgets.
"""

from .core.constants import APP_ID, APP_TITLE, APP_VERSION
from .core.pty_session import PtySession
from .core.vt_parser import VtParser, TerminalBuffer
from .core.themes import ThemeResolver, BUILTIN_THEMES

from .data.models import TerminalTabModel, QuickCommandItem
from .data.storage import TerminalStorage, terminal_storage

from .controllers.terminal_controller import TerminalController

from .views.main_view import TerminalMainView
from .views.settings_view import TerminalSettingsView

from .widgets.tab_bar import VitreTabBar, TabItemWidget
from .widgets.tab_view import VitreTabView, TerminalPaneContainer
from .widgets.terminal_widget import TerminalWidget, TerminalSearchBar

from .window import VitreTerminalWindow, create_terminal_widget
from .app import VitreTerminalApp

__version__ = APP_VERSION
__app_name__ = APP_ID

__all__ = [
    # Application & Windows
    "VitreTerminalApp",
    "VitreTerminalWindow",
    "create_terminal_widget",

    # Controller
    "TerminalController",

    # Data Layer
    "TerminalTabModel",
    "QuickCommandItem",
    "TerminalStorage",
    "terminal_storage",

    # Views
    "TerminalMainView",
    "TerminalSettingsView",

    # Widgets
    "VitreTabBar",
    "TabItemWidget",
    "VitreTabView",
    "TerminalPaneContainer",
    "TerminalWidget",
    "TerminalSearchBar",

    # Core
    "PtySession",
    "VtParser",
    "TerminalBuffer",
    "ThemeResolver",
    "BUILTIN_THEMES",
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
]
