# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Views Subpackage
Contains visual presentations and overlays for the screen recorder.
"""

from src.vitre_screcorder.views.bar_view import (
    VitreRecorderBar,
    VitreRecorderSettingsDialog,
    VitreRecorderSettingsPopover,
)
from src.vitre_screcorder.views.overlay_view import (
    VitreAreaOverlay,
)

__all__ = [
    "VitreRecorderBar",
    "VitreRecorderSettingsDialog",
    "VitreRecorderSettingsPopover",
    "VitreAreaOverlay",
]

