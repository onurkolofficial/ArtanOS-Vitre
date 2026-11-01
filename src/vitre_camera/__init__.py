# -*- coding: utf-8 -*-
"""
Vitre Camera (vitre-camera) - Modern System Camera Suite for Artan Linux (Vitre DE).
Provides photo shooting, video recording, multi-device camera selection (USB, wireless, integrated),
timer countdown, grid overlays, and full system integration.
"""

from .core.constants import APP_ID, APP_VERSION
from .core.models import CameraConfig, CameraDeviceItem
from .controllers.camera_controller import CameraController
from .views.main_view import CameraMainView, VitreCameraContentWidget
from .window import VitreCameraWindow, create_camera_widget
from .app import VitreCameraApp

__version__ = APP_VERSION

__all__ = [
    "APP_ID",
    "APP_VERSION",
    "VitreCameraApp",
    "VitreCameraWindow",
    "CameraMainView",
    "VitreCameraContentWidget",
    "create_camera_widget",
    "CameraController",
    "CameraConfig",
    "CameraDeviceItem",
]
