# -*- coding: utf-8 -*-
"""
Vitre UI - Core Framework Subsystem
Foundational tokens, theme engine, lifecycle management, responsive layout, animations, and icons.
"""
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import (
    ThemeMode, VitrePalette, VitreTheme, DARK_PALETTE, LIGHT_PALETTE, theme
)
from src.vitre_ui.core.app_settings import AppSettings
from src.vitre_ui.core.application import (
    VitreApplication, VitreApp, LifecycleState, SingleInstanceGuard, WindowStateManager
)
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_ui.core.svgicons import SvgIconHelper, HAS_SVG
from src.vitre_ui.core.responsive import (
    Breakpoint, VitreBreakpoint, VitreResponsiveMixin, VitreAdaptiveContainer
)

from src.vitre_ui.core.element import (
    is_widget_valid,
    VitreRegistry,
    VitreElementMixin,
    VitreElement,
    VitreWidget,
)

__all__ = [
    "Colors",
    "ThemeMode",
    "VitrePalette",
    "VitreTheme",
    "DARK_PALETTE",
    "LIGHT_PALETTE",
    "theme",
    "AppSettings",
    "VitreApplication",
    "VitreApp",
    "LifecycleState",
    "SingleInstanceGuard",
    "WindowStateManager",
    "WidgetAnimator",
    "FrostedGlassMixin",
    "SvgIconHelper",
    "HAS_SVG",
    "Breakpoint",
    "VitreBreakpoint",
    "VitreResponsiveMixin",
    "VitreAdaptiveContainer",
    "is_widget_valid",
    "VitreRegistry",
    "VitreElementMixin",
    "VitreElement",
    "VitreWidget",
]
