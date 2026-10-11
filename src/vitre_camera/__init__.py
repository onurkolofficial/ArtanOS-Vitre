# -*- coding: utf-8 -*-
"""
Vitre Camera (vitre-camera) - Modern System Camera Suite for Artan Linux (Vitre DE).
Provides photo shooting, video recording, multi-device camera selection (USB, wireless, integrated),
timer countdown, grid overlays, and full system integration.
"""

from .window import VitreCameraWindow, VitreCameraContentWidget, create_camera_widget

__version__ = "1.0.0.202610"

__all__ = [
    "VitreCameraWindow",
    "VitreCameraContentWidget",
    "create_camera_widget",
]

