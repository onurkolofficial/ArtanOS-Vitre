# -*- coding: utf-8 -*-
"""
Vitre UI - Surfaces Subsystem
Base acrylic glass surfaces, application windows, headerbars, tab bars, cards, and desktop panels.
"""
from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.surfaces.window import VitreWindow
from src.vitre_ui.surfaces.headerbar import VitreHeaderBar
from src.vitre_ui.surfaces.window_controls import VitreWindowControls
from src.vitre_ui.surfaces.tabbar import VitreTabBar, VitreTabWidget, VitreTabItem
from src.vitre_ui.surfaces.panel import VitrePanel, DockContainer, DockScrollArea, is_widget_valid
from src.vitre_ui.surfaces.card import VitreCard, VitreSettingRow, VitreSettingCard, VitreNavCard
from src.vitre_ui.surfaces.layout import (
    VitreLayout,
    VitreRow,
    VitreColumn,
    VitreGrid,
    VitreStack,
    VitreViewStack,
    VitreGridLayout,
    VitreStackedLayout,
)
from src.vitre_ui.surfaces.desktop import (
    VitreDesktopSurface,
    VitreDesktopShortcut,
    VitreRubberBand,
)
from src.vitre_ui.surfaces.launcher import VitreLauncherSurface
from src.vitre_ui.surfaces.backdrop import VitreBackdrop, VitreBackdropOverlay
from src.vitre_ui.surfaces.window_switcher import (
    VitreWindowSwitcher,
    VitreAltTabSwitcher,
    VitreAltTabCard,
    VitreAltTabEmptyState,
    AltTabSwitcherOverlay,
    AltTabCardWidget,
    AltTabEmptyStateWidget,
)
from src.vitre_ui.surfaces.lock_screen import (
    VitreLockScreen,
    LockScreenOverlay,
    VitreLoginCard,
    LoginCard,
    VitreAuthCard,
    VitreUserListDrawer,
    UserListDrawer,
)
from src.vitre_ui.surfaces.session_screen import (
    VitreSessionScreen,
    VitreGreeter,
    GreeterWindow,
    ArtanGreeter,
)
from src.vitre_ui.controls.spacer import VitreSpacer
__all__ = [
    "VitreSurface",
    "VitreBackdrop",
    "VitreBackdropOverlay",
    "VitreLockScreen",
    "LockScreenOverlay",
    "VitreLoginCard",
    "LoginCard",
    "VitreAuthCard",
    "VitreUserListDrawer",
    "UserListDrawer",
    "VitreSessionScreen",
    "VitreGreeter",
    "GreeterWindow",
    "ArtanGreeter",
    "VitreWindowSwitcher",
    "VitreAltTabSwitcher",
    "VitreAltTabCard",
    "VitreAltTabEmptyState",
    "AltTabSwitcherOverlay",
    "AltTabCardWidget",
    "AltTabEmptyStateWidget",
    "VitreLauncherSurface",
    "VitreDesktopSurface",
    "VitreDesktopShortcut",
    "VitreRubberBand",
    "VitreWindow",
    "VitreHeaderBar",
    "VitreWindowControls",
    "VitreTabBar",
    "VitreTabWidget",
    "VitreTabItem",
    "VitrePanel",
    "DockContainer",
    "DockScrollArea",
    "is_widget_valid",
    "VitreCard",
    "VitreSettingRow",
    "VitreSettingCard",
    "VitreNavCard",
    "VitreLayout",
    "VitreRow",
    "VitreColumn",
    "VitreGrid",
    "VitreStack",
    "VitreViewStack",
    "VitreGridLayout",
    "VitreStackedLayout",
    "VitreSpacer",
]
