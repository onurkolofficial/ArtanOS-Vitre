# -*- coding: utf-8 -*-
"""
Vitre Notepad - Application Lifecycle Implementation (VitreNotepadApp)
Standardized native Artan OS text editor and markdown viewer powered by VitreApplication.
"""

import argparse
import os
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_notepad.core.constants import APP_ID, APP_VERSION, APP_TITLE
from src.vitre_notepad.window import VitreNotepadWindow


class VitreNotepadApp(VitreApplication):
    """
    Native Vitre Notepad Application Lifecycle Controller.
    Features:
    - Multi-instance notepad support (single_instance=False)
    - CLI argument parsing for target text / markdown files
    - Tab state and recent file management
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Notepad"),
            icon="notepad",
            version=APP_VERSION,
            single_instance=False,
            default_settings={
                "word_wrap": True,
                "markdown_preview": False,
                "tab_size": 4,
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds positional and named file path argument."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--path",
            dest="named_path",
            default=None,
            help=_("Path to file to open")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreNotepadWindow."""
        target_path = None
        other_paths: List[str] = []

        if self._parsed_args:
            raw_path = None
            if getattr(self._parsed_args, "named_path", None):
                raw_path = self._parsed_args.named_path
            elif getattr(self._parsed_args, "files", None) and len(self._parsed_args.files) > 0:
                raw_path = self._parsed_args.files[0]
                other_paths = self._parsed_args.files[1:]
            elif getattr(self._parsed_args, "file_path", None):
                raw_path = self._parsed_args.file_path

            if raw_path:
                cleaned = str(raw_path).strip("'\"")
                target_path = Path(cleaned).resolve()

        is_admin = None
        if (
            (self._parsed_args and getattr(self._parsed_args, "as_admin", False))
            or os.environ.get("VITRE_ADMIN") == "1"
            or os.environ.get("ARTAN_ADMIN") == "1"
        ):
            is_admin = True

        win = VitreNotepadWindow(initial_path=target_path, as_admin=is_admin)

        for op in other_paths:
            cleaned_op = str(op).strip("'\"")
            p = Path(cleaned_op).resolve()
            if p.exists() and p.is_file():
                win.content_widget.open_file(p)

        return win

    def on_open_file(self, file_path: str) -> None:
        """Brings window to front and loads the specified document."""
        super().on_open_file(file_path)
        if isinstance(self.main_window, VitreNotepadWindow):
            p = Path(str(file_path).strip("'\"")).resolve()
            if p.exists() and p.is_file():
                self.main_window.content_widget.open_file(p)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings window to front and opens the specified file in a new tab."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreNotepadWindow):
            return

        cw = self.main_window.content_widget
        for i, arg in enumerate(args):
            clean_arg = str(arg).strip("'\"")
            if clean_arg.startswith("-"):
                if clean_arg in ("--path", "-p") and i + 1 < len(args):
                    p_val = str(args[i + 1]).strip("'\"")
                    p = Path(cwd) / p_val if not Path(p_val).is_absolute() else Path(p_val)
                    if p.exists() and p.is_file():
                        cw.open_file(p.resolve())
                continue

            # Positional argument candidate
            candidate = Path(cwd) / clean_arg if not Path(clean_arg).is_absolute() else Path(clean_arg)
            if candidate.exists() and candidate.is_file():
                cw.open_file(candidate.resolve())

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists editor preferences."""
        if isinstance(self.main_window, VitreNotepadWindow):
            cw = self.main_window.content_widget
            state_dict["word_wrap"] = cw.toolbar.btn_wrap.isChecked()
            state_dict["markdown_preview"] = cw.toolbar.btn_markdown.isChecked()

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores editor preferences."""
        if isinstance(self.main_window, VitreNotepadWindow):
            cw = self.main_window.content_widget
            if "word_wrap" in state_dict:
                cw.toolbar.btn_wrap.setChecked(bool(state_dict["word_wrap"]))
            if "markdown_preview" in state_dict:
                cw.toolbar.btn_markdown.setChecked(bool(state_dict["markdown_preview"]))


__all__ = ["VitreNotepadApp"]
