# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Application Lifecycle (VitreScrecorderApp)
Subclasses VitreApplication to integrate with the Vitre OS application lifecycle,
AppSettings persistence, theme management, IPC, and CLI argument parsing.
"""

from __future__ import annotations

import argparse
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.application import VitreApplication
from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    MODE_SCREENSHOT,
    MODE_RECORD,
)
from src.vitre_screcorder.data.models import RecorderConfig
from src.vitre_screcorder.data.storage import RecorderSettingsStorage
from src.vitre_screcorder.controllers.recorder_controller import RecorderController
from src.vitre_screcorder.window import VitreRecorderBar


class VitreScrecorderApp(VitreApplication):
    """
    Native Vitre Application managing Screen Recorder lifecycle and commands.
    """

    def __init__(self, **kwargs):
        super().__init__(
            app_id=APP_ID,
            app_title=APP_TITLE,
            icon="screen_recorder",
            version=APP_VERSION,
            single_instance=True,
            default_settings={"recorder": RecorderConfig().to_dict()},
            **kwargs,
        )
        self.hud_bar: Optional[VitreRecorderBar] = None
        self.controller: Optional[RecorderController] = None

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Configures CLI flags for screenshot, recording, and area capture."""
        parser = super()._create_arg_parser()
        parser.description = _("Vitre Screen Recorder - Screenshot and Screen Recording")
        parser.add_argument(
            "--mode",
            choices=[MODE_SCREENSHOT, MODE_RECORD],
            default=None,
            help=_("Start directly in this mode (screenshot or record)"),
        )
        parser.add_argument(
            "--area",
            action="store_true",
            help=_("Capture a selected area instead of the full screen"),
        )
        parser.add_argument(
            "--full",
            action="store_true",
            help=_("Immediately capture full screen"),
        )
        parser.add_argument(
            "--delay",
            type=int,
            choices=[0, 3, 5],
            default=None,
            help=_("Seconds to wait before capturing (0, 3 or 5)"),
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates and centers the floating horizontal HUD recorder bar."""
        args = getattr(self, "_parsed_args", None)
        storage = RecorderSettingsStorage(getattr(self, "settings", None))
        self.controller = RecorderController(storage=storage)

        target_mode = MODE_SCREENSHOT
        if args and getattr(args, "mode", None) == MODE_RECORD:
            target_mode = MODE_RECORD

        self.hud_bar = VitreRecorderBar(mode=target_mode, controller=self.controller)

        if args and getattr(args, "delay", None) is not None:
            self.hud_bar.delay_seconds = args.delay

        if args and getattr(args, "area", False):
            if target_mode == MODE_RECORD:
                QTimer.singleShot(200, self.hud_bar._trigger_record_area_selection)
            else:
                QTimer.singleShot(200, self.hud_bar._trigger_area_selection)
        elif args and getattr(args, "full", False):
            QTimer.singleShot(200, self.hud_bar._trigger_full_screen)

        return self.hud_bar

    def on_start(self) -> None:
        """Ensures floating HUD bar is brought to front on application launch."""
        if self.hud_bar:
            self.hud_bar.show_hud()

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Handles secondary invocations forwarding CLI flags to running bar."""
        if self.hud_bar:
            self.hud_bar.show_hud()
            if "--mode" in args:
                try:
                    idx = args.index("--mode")
                    if idx + 1 < len(args):
                        self.hud_bar.switch_mode(args[idx + 1])
                except Exception:
                    pass
            elif any("record" in a for a in args):
                self.hud_bar.switch_mode(MODE_RECORD)
            elif any("screenshot" in a for a in args):
                self.hud_bar.switch_mode(MODE_SCREENSHOT)

            if "--area" in args:
                if self.hud_bar.mode == MODE_RECORD:
                    QTimer.singleShot(200, self.hud_bar._trigger_record_area_selection)
                else:
                    QTimer.singleShot(200, self.hud_bar._trigger_area_selection)
            elif "--full" in args:
                QTimer.singleShot(200, self.hud_bar._trigger_full_screen)

    def on_open_file(self, file_path: str) -> None:
        """Called if a file path is passed via IPC."""
        if self.hud_bar:
            self.hud_bar.show_hud()

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists active recorder preferences on shutdown."""
        if self.controller:
            self.controller.save_config()
            state_dict["recorder"] = self.controller.config.to_dict()

    def on_terminate(self) -> None:
        """Stops any active recording cleanly before shutdown."""
        if self.controller and self.controller.recorder.is_recording:
            self.controller.stop_recording()

    def activate_main_window(self) -> None:
        """Activates and raises the floating HUD bar."""
        if self.hud_bar:
            self.hud_bar.show_hud()


__all__ = [
    "VitreScrecorderApp",
]
