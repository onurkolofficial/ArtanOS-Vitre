# -*- coding: utf-8 -*-
"""
Vitre Files - Application Lifecycle Implementation (VitreFilesApp)
Standardized native Artan OS file manager powered by VitreApplication.
"""

import os
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_files.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, ViewMode, IconSize
)
from src.vitre_files.window import VitreFilesWindow


class VitreFilesApp(VitreApplication):
    """
    Native Vitre Files Application Lifecycle Controller.
    Features:
    - Single-instance IPC management with automated argument forwarding
    - Opening directories in new tabs on secondary launches
    - State persistence (view mode, icon size, hidden files preference)
    - Full CLI argument parsing support
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Files"),
            icon="folder",
            version=APP_VERSION,
            single_instance=True,
            default_settings={
                "appearance.theme_override": "system",
                "files.view_mode": "grid",
                "files.icon_size": "medium",
                "files.show_hidden": False,
                "files.confirm_delete": True,
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom path and view flags to CLI parser."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--path", "-p",
            dest="named_path",
            default=None,
            help=_("Path of directory to open")
        )
        parser.add_argument(
            "--show-hidden",
            dest="cli_show_hidden",
            action="store_true",
            default=False,
            help=_("Show hidden files and folders")
        )
        return parser

    def parse_arguments(self, argv: Optional[List[str]] = None) -> argparse.Namespace:
        args = super().parse_arguments(argv)
        if args:
            files = getattr(args, "files", [])
            args.dir_path = files[0] if (files and isinstance(files, list)) else None
        return args

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreFilesWindow."""
        target_path = None
        if self._parsed_args:
            path_str = getattr(self._parsed_args, "named_path", None) or getattr(self._parsed_args, "dir_path", None)
            if not path_str and getattr(self._parsed_args, "files", None):
                path_str = self._parsed_args.files[0]
            if path_str:
                clean_path = str(path_str).strip("'\"")
                cand = Path(clean_path).expanduser().resolve()
                if cand.exists():
                    target_path = cand if cand.is_dir() else cand.parent

        as_admin = None
        if (
            (self._parsed_args and getattr(self._parsed_args, "as_admin", False))
            or os.environ.get("VITRE_ADMIN") == "1"
            or os.environ.get("ARTAN_ADMIN") == "1"
        ):
            as_admin = True
        return VitreFilesWindow(initial_path=target_path, as_admin=as_admin)

    def on_start(self) -> None:
        """Configures options from CLI arguments or persistent settings upon start."""
        try:
            from src.vitre_shell.services.cursor_service import install_global_cursor_filter
            install_global_cursor_filter(self._qapp)
        except Exception:
            pass

        if not isinstance(self.main_window, VitreFilesWindow):
            return

        cw = self.main_window.content_widget

        # 1. Check CLI show hidden flag
        if self._parsed_args and getattr(self._parsed_args, "cli_show_hidden", False):
            cw.toolbar.set_show_hidden(True)
            if cw.service:
                cw.service.set_show_hidden(True)
        else:
            saved_hidden = self.settings.get("files.show_hidden", False)
            cw.toolbar.set_show_hidden(saved_hidden)
            if cw.service:
                cw.service.set_show_hidden(saved_hidden)

        # 2. View Mode
        saved_view = self.settings.get("files.view_mode", "grid")
        cw.set_view_mode(ViewMode.LIST if saved_view == "list" else ViewMode.GRID)

        # 3. Icon Size
        saved_size = self.settings.get("files.icon_size", "medium")
        try:
            cw.set_icon_size(IconSize(saved_size))
        except Exception:
            pass

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings main window to front and opens specified path in a new tab."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreFilesWindow):
            return

        cw = self.main_window.content_widget

        target_path = None
        for i, arg in enumerate(args):
            if arg.startswith("-"):
                if arg in ("--path", "-p") and i + 1 < len(args):
                    p = Path(cwd) / args[i + 1] if not Path(args[i + 1]).is_absolute() else Path(args[i + 1])
                    if p.exists():
                        target_path = p if p.is_dir() else p.parent
                        break
                continue

            # Candidate positional argument
            cand = Path(cwd) / arg if not Path(arg).is_absolute() else Path(arg)
            if cand.exists():
                target_path = cand if cand.is_dir() else cand.parent
                break

        if target_path:
            cw.create_tab(initial_path=target_path, switch_to=True)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists file manager state."""
        if isinstance(self.main_window, VitreFilesWindow):
            cw = self.main_window.content_widget
            state_dict["files.view_mode"] = "list" if cw.service and cw.service.view_mode == ViewMode.LIST else "grid"
            state_dict["files.icon_size"] = cw._current_icon_size.value
            state_dict["files.show_hidden"] = cw.service.show_hidden if cw.service else False

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores file manager preferences."""
        if isinstance(self.main_window, VitreFilesWindow):
            cw = self.main_window.content_widget
            if "files.view_mode" in state_dict:
                cw.set_view_mode(ViewMode.LIST if state_dict["files.view_mode"] == "list" else ViewMode.GRID)
            if "files.icon_size" in state_dict:
                try:
                    cw.set_icon_size(IconSize(state_dict["files.icon_size"]))
                except Exception:
                    pass
            if "files.show_hidden" in state_dict:
                cw.toolbar.set_show_hidden(state_dict["files.show_hidden"])
                if cw.service:
                    cw.service.set_show_hidden(state_dict["files.show_hidden"])


__all__ = ["VitreFilesApp"]
