# -*- coding: utf-8 -*-
"""
On-Screen Display (OSD) for Vitre Desktop Environment.
Re-exports the standardized Vitre UI OSD components from `src.vitre_ui.dialogs.osd`.
Maintains complete backwards compatibility for Vitre Shell components while leveraging
centralized VitreSurface frosted-glass acrylic blur, noise grain, and theme-accent gradients.
"""

from src.vitre_ui.dialogs.osd import (
    VitreOSD,
    VitreLevelBar,
    OSD,
)

__all__ = [
    "VitreOSD",
    "VitreLevelBar",
    "OSD",
]
