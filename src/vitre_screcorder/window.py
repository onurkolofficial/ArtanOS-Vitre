# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Window Scaffold (window.py)
Exports the primary VitreRecorderBar HUD surface and factory helpers.
"""

from __future__ import annotations

from typing import Optional
from PySide6.QtWidgets import QWidget

from src.vitre_screcorder.core.constants import MODE_SCREENSHOT
from src.vitre_screcorder.views.bar_view import VitreRecorderBar

VitreRecorderWindow = VitreRecorderBar


def create_screcorder_hud(mode: str = MODE_SCREENSHOT, parent: Optional[QWidget] = None) -> VitreRecorderBar:
    """Factory function creating the floating HUD bar."""
    return VitreRecorderBar(mode=mode, parent=parent)


__all__ = [
    "VitreRecorderBar",
    "VitreRecorderWindow",
    "create_screcorder_hud",
]
