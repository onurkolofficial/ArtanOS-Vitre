# -*- coding: utf-8 -*-
"""
Vitre Terminal - Application Lifecycle Implementation (VitreTerminalApp)
Standardized native Artan Linux terminal emulator powered by VitreApplication.
"""

import sys
import os
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication, VitreTheme, ThemeMode, VitrePalette
from src.vitre_terminal.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, DEFAULT_CONFIG
)
from src.vitre_terminal.data.storage.terminal_storage import terminal_storage
from src.vitre_terminal.window import VitreTerminalWindow


class VitreTerminalApp(VitreApplication):
    """
    Native Vitre Terminal Application Lifecycle Controller.
    Features:
    - Clean architecture decoupled MVC pattern
    - Standard VitreApplication lifecycle hooks
    - Comprehensive CLI arguments (-e/--command, --working-directory, -t/--title)
    - Multi-instance terminal support (single_instance=False)
    - Automated window geometry and theme synchronization
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=APP_TITLE,
            icon="terminal",
            version=APP_VERSION,
            single_instance=False,
            default_settings=DEFAULT_CONFIG,
            parent=parent
        )
        self.storage = terminal_storage

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Configures terminal CLI parameters."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "-e", "--command", "--execute",
            dest="command",
            default="",
            help=_("Command to execute inside the terminal (e.g. -e 'top' or -e 'bash')")
        )
        parser.add_argument(
            "--working-directory",
            dest="working_dir",
            default="",
            help=_("Initial working directory")
        )
        # Compatibility alias
        parser.add_argument(
            "--dir",
            dest="working_dir",
            default=argparse.SUPPRESS,
            help=argparse.SUPPRESS,
        )
        parser.add_argument(
            "-t", "--title",
            dest="title",
            default="",
            help=_("Initial window and tab title")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the primary VitreTerminalWindow."""
        cmd = ""
        wdir = ""
        title = ""

        if self._parsed_args:
            cmd = getattr(self._parsed_args, "command", "") or ""
            wdir = getattr(self._parsed_args, "working_dir", "") or ""
            if wdir:
                wdir = str(wdir).strip("'\"")
            title = getattr(self._parsed_args, "title", "") or ""
            # If extra files passed without -e, treat as start command
            if not cmd and self._parsed_args.files:
                cmd = " ".join(self._parsed_args.files)

        return VitreTerminalWindow(
            initial_dir=wdir,
            start_command=cmd,
            initial_title=title
        )

    def on_init(self) -> None:
        """Synchronizes terminal storage with application settings."""
        pass

    def on_start(self) -> None:
        """Called immediately after main window is displayed."""
        if isinstance(self.main_window, VitreTerminalWindow):
            title = getattr(self._parsed_args, "title", "") if self._parsed_args else ""
            if title and title != "Terminal":
                tb = self.main_window.tab_view.tab_bar
                if tb.active_tab_id:
                    tb.update_tab_title(tb.active_tab_id, title)

    def on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None:
        """Updates window styling on system theme change."""
        if isinstance(self.main_window, VitreTerminalWindow):
            self.main_window._apply_theme_style()

    def on_locale_changed(self, locale_code: str) -> None:
        """Propagates language changes to terminal UI."""
        if isinstance(self.main_window, VitreTerminalWindow):
            self.main_window.retranslate_ui()

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists open tab state and controller session."""
        if isinstance(self.main_window, VitreTerminalWindow) and hasattr(self.main_window, "controller"):
            state_dict.update(self.main_window.controller.save_session_state())

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores session state if requested."""
        pass

    def on_terminate(self) -> None:
        """Cleanly releases PTY and background resources."""
        pass


__all__ = ["VitreTerminalApp"]
