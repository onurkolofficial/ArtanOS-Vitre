# -*- coding: utf-8 -*-
"""
Vitre UI - Animations Subsystem
Provides hardware-accelerated animations, theme transition overlays,
and visual effects for ArtanOS native applications.
"""

from src.vitre_ui.animations.theme_transition import (
    ThemeTransitionOverlay,
    start_theme_transition,
    RippleWaveOverlay,
    CrossfadeOverlay,
)

__all__ = [
    "ThemeTransitionOverlay",
    "start_theme_transition",
    "RippleWaveOverlay",
    "CrossfadeOverlay",
]

