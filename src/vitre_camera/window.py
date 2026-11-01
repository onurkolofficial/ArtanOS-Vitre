# -*- coding: utf-8 -*-
"""
Vitre Camera - Window Implementation (VitreCameraWindow)
Standardized native Artan OS frameless acrylic window powered by VitreWindow.
"""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow
from src.vitre_camera.core.constants import (
    APP_ID, APP_TITLE, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_camera.views.main_view import CameraMainView, VitreCameraContentWidget


class VitreCameraWindow(VitreWindow):
    """
    Standalone frameless acrylic window hosting Vitre Camera Suite.
    Integrates standard Vitre header bar, window control buttons, and acrylic blur.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Camera"),
            app_id=APP_ID,
            icon="camera",
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            parent=parent
        )

        self.content_widget = CameraMainView(parent=self)
        self.set_content_widget(self.content_widget)

    @property
    def controller(self):
        """Convenience property for accessing the camera controller."""
        return self.content_widget.controller


def create_camera_widget(theme=None) -> VitreCameraContentWidget:
    """Factory function for creating an embedded Camera widget in the Window Manager."""
    return VitreCameraContentWidget(theme=theme)


__all__ = [
    "VitreCameraWindow",
    "CameraMainView",
    "VitreCameraContentWidget",
    "create_camera_widget",
]
