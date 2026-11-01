# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Application Lifecycle Implementation (VitreDebInstallerApp)
Standardized native Artan Linux package installer powered by VitreApplication.
"""

import sys
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication, VitreTheme, VitrePalette
from src.vitre_debinstaller.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, DEFAULT_CONFIG
)
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)
from src.vitre_debinstaller.window import VitreDebInstallerWindow


class VitreDebInstallerApp(VitreApplication):
    """
    Native Vitre Package Installer Application Lifecycle Controller.
    Features:
    - Multi-instance package installer support (single_instance=False)
    - CLI argument parsing for .deb package paths and simulation flags
    - Dynamic localization and theme synchronization
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Package Installer"),
            icon="package",
            version=APP_VERSION,
            single_instance=False,
            default_settings=DEFAULT_CONFIG,
            parent=parent
        )
        self.storage = deb_installer_storage

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Configures installer CLI parameters."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--path",
            dest="named_path",
            default=None,
            help=_("Path to .deb package file")
        )
        parser.add_argument(
            "-s", "--simulate",
            action="store_true",
            default=False,
            help=_("Run in simulation mode without root or filesystem changes")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the primary VitreDebInstallerWindow."""
        target_path: Optional[Path] = None

        if self._parsed_args:
            if getattr(self._parsed_args, "simulate", False):
                self.storage.set("simulate_mode", True)

            raw_file = (
                getattr(self._parsed_args, "named_path", None)
                or getattr(self._parsed_args, "file", None)
                or (self._parsed_args.files[0] if getattr(self._parsed_args, "files", None) else None)
            )
            if raw_file:
                clean_path = str(raw_file).strip().strip("'\"")
                if clean_path.startswith("file://"):
                    clean_path = clean_path[7:]
                p = Path(clean_path).resolve()
                if p.exists() and p.is_file():
                    target_path = p

        win = VitreDebInstallerWindow(
            initial_deb_path=target_path,
            storage=self.storage
        )
        self._main_window = win
        return win

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Handles secondary instance CLI invocations by loading the requested package."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreDebInstallerWindow):
            return

        for i, arg in enumerate(args):
            if arg in ("-s", "--simulate"):
                self.storage.set("simulate_mode", True)
                continue
            if arg in ("--path", "-p") and i + 1 < len(args):
                p = Path(cwd) / args[i + 1] if not Path(args[i + 1]).is_absolute() else Path(args[i + 1])
                if p.exists() and p.is_file():
                    self.main_window.load_package(p)
                    return
            if not arg.startswith("-"):
                clean = arg.strip()
                if clean.startswith("file://"):
                    clean = clean[7:]
                candidate = Path(cwd) / clean if not Path(clean).is_absolute() else Path(clean)
                if candidate.exists() and candidate.is_file():
                    self.main_window.load_package(candidate)
                    return

    def on_init(self) -> None:
        """Called upon application initialization."""
        pass

    def on_theme_changed(self, mode: Any, theme: VitrePalette) -> None:
        """Synchronizes active theme palette."""
        super().on_theme_changed(mode, theme)
        if isinstance(self.main_window, VitreDebInstallerWindow):
            if hasattr(self.main_window.content_widget, "settings_view"):
                self.main_window.content_widget.settings_view.apply_palette(theme)

    def on_locale_changed(self, locale: str) -> None:
        """Handles locale switch across window and views."""
        super().on_locale_changed(locale)
        if isinstance(self.main_window, VitreDebInstallerWindow):
            self.main_window.retranslate_ui()
