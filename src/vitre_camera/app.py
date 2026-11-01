# -*- coding: utf-8 -*-
"""
Vitre Camera - Application Lifecycle Implementation (VitreCameraApp)
Standardized native Artan OS camera application powered by VitreApplication.
"""

import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_camera.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, MODE_PHOTO, MODE_VIDEO, ALL_MODES
)
from src.vitre_camera.window import VitreCameraWindow


class VitreCameraApp(VitreApplication):
    """
    Native Vitre Camera Application Lifecycle Controller.
    Features:
    - Multi-instance camera support (single_instance=False)
    - State persistence (camera mode, aspect ratio, last folder)
    - Automated window geometry management
    - CLI arguments for initial capture mode
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Camera"),
            icon="camera",
            version=APP_VERSION,
            single_instance=False,
            default_settings={
                "mode": MODE_PHOTO,
                "aspect_ratio": "16:9",
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom --mode CLI parameter."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--mode",
            choices=ALL_MODES,
            default=None,
            help=_("Initial camera mode (photo or video)")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreCameraWindow."""
        return VitreCameraWindow()

    def on_start(self) -> None:
        """Configures initial mode from CLI args or persistent settings."""
        if not isinstance(self.main_window, VitreCameraWindow):
            return

        target_mode = None
        if self._parsed_args and getattr(self._parsed_args, "mode", None):
            target_mode = self._parsed_args.mode

        if not target_mode:
            target_mode = self.settings.get("mode", MODE_PHOTO)

        if target_mode in ALL_MODES:
            self.main_window.content_widget.controls_bar._set_mode(target_mode)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings existing camera window to front and updates mode if requested."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreCameraWindow):
            return

        for i, arg in enumerate(args):
            if arg == "--mode" and i + 1 < len(args):
                mode_name = args[i + 1].lower()
                if mode_name in ALL_MODES:
                    self.main_window.content_widget.controls_bar._set_mode(mode_name)
            elif arg.startswith("--mode="):
                mode_name = arg.split("=", 1)[1].lower()
                if mode_name in ALL_MODES:
                    self.main_window.content_widget.controls_bar._set_mode(mode_name)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists active capture mode and aspect ratio."""
        if isinstance(self.main_window, VitreCameraWindow):
            cfg = self.main_window.content_widget.config
            state_dict["mode"] = cfg.mode
            state_dict["aspect_ratio"] = cfg.aspect_ratio


__all__ = ["VitreCameraApp"]

