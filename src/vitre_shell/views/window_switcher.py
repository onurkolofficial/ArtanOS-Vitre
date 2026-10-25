# -*- coding: utf-8 -*-
"""
Vitre Shell Alt+Tab Window Switcher (Pencere Değiştirici)
Re-exports the standardized Vitre UI window switcher components from `src.vitre_ui.surfaces.window_switcher`.
Maintains complete backwards compatibility for Vitre Shell views while leveraging
centralized VitreBackdrop frosted glass blur, noise grain, and highlight scrim levels.
"""

from src.vitre_ui.surfaces.window_switcher import (
    VitreWindowSwitcher,
    VitreAltTabSwitcher,
    VitreAltTabCard,
    VitreAltTabEmptyState,
    AltTabSwitcherOverlay,
    AltTabCardWidget,
    AltTabEmptyStateWidget,
)

__all__ = [
    "VitreWindowSwitcher",
    "VitreAltTabSwitcher",
    "VitreAltTabCard",
    "VitreAltTabEmptyState",
    "AltTabSwitcherOverlay",
    "AltTabCardWidget",
    "AltTabEmptyStateWidget",
]
