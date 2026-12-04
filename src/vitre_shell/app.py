# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Application Lifecycle Architecture (VitreShellApp)
Native ArtanOS desktop environment shell application powered by VitreApplication.

Manages:
- Desktop shell lifecycle (INIT -> READY -> RUNNING -> SUSPENDED -> TERMINATED)
- System theming and dynamic theme/locale reactive propagation
- Cursor theme environment configuration and global event filtering
- Startup sounds, service bridge polling, and fallback process cleanup
- Windowed mode vs fullscreen mode CLI flags
"""

import sys
import os
import signal
import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Qt, QObject, QTimer, QLoggingCategory
from PySide6.QtWidgets import QApplication, QWidget

from src.vitre_shell.core.i18n import _, set_language, is_rtl
from src.vitre_shell.core.config import config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.services.cursor_service import install_global_cursor_filter
from src.vitre_ui import VitreApplication, ThemeMode, VitrePalette


class VitreShellApp(VitreApplication):
    """
    Standardized Application Lifecycle Controller for Vitre Desktop Shell.
    Inherits from VitreApplication for unified ArtanOS application architecture.
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id="vitre-shell",
            app_title=_("Vitre Desktop"),
            icon="artan",
            version="1.0.0.202612",
            single_instance=True,
            default_settings={
                "windowed": False
            },
            parent=parent
        )
        self.bridge: Optional[ServiceBridge] = None
        self.shell_theme: Optional[Theme] = None
        self.desktop: Optional[QWidget] = None

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Extends standard argument parser with shell-specific flags."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "-w", "--windowed",
            action="store_true",
            default=False,
            help=_("Run desktop shell embedded in a window instead of fullscreen")
        )
        return parser

    def on_init(self) -> None:
        """Configures environment, cursors, theme, and service bridge before UI creation."""
        # 1. Configure XCURSOR environment variables from settings
        if "XCURSOR_THEME" not in os.environ:
            _ct = str(config.get("cursor.theme", default="vitre_dark"))
            _cs = str(config.get("cursor.size", default=28))
            os.environ["XCURSOR_THEME"] = _ct
            os.environ["XCURSOR_SIZE"] = str(_cs)

        # 2. Layout direction for RTL/LTR
        set_language(config.get("locale", "auto"))
        if is_rtl():
            QApplication.setLayoutDirection(Qt.RightToLeft)
        else:
            QApplication.setLayoutDirection(Qt.LeftToRight)

        # 3. Apply shell theme to QApplication
        self.shell_theme = Theme(config)
        self.shell_theme.apply(self.qapp)

        # 4. Install global cursor event filter
        install_global_cursor_filter(self.qapp)

        # 5. Initialize hardware and background service bridge
        self.bridge = ServiceBridge(poll_ms=1000)

    def create_main_window(self) -> Optional[QWidget]:
        """Instantiates the primary VitreDesktop surface."""
        from src.vitre_shell.main import Desktop

        if self.bridge is None:
            self.bridge = ServiceBridge(poll_ms=1000)
        if self.shell_theme is None:
            self.shell_theme = Theme(config)

        self.desktop = Desktop(self.bridge, self.shell_theme)
        return self.desktop

    def on_start(self) -> None:
        """Handles showing desktop window/fullscreen, chime playback, and polling."""
        is_windowed = False
        if self._parsed_args and getattr(self._parsed_args, "windowed", False):
            is_windowed = True
        elif "--windowed" in sys.argv or "-w" in sys.argv:
            is_windowed = True

        if self.desktop:
            if is_windowed:
                self.desktop.show()
            else:
                self.desktop.showFullScreen()

        # Keep the compositor-level fallback alive and pointed at the selected
        # wallpaper.  Killing swaybg used to leave a black desktop behind any
        # transient Shell repaint (theme switch, panel rebuild, restart).
        try:
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            from src.vitre_shell.services.swaybg_service import sync_swaybg_wallpaper
            sync_swaybg_wallpaper(wallpaper_service.current_wallpaper)
        except Exception:
            pass

        # Play system startup greeting chime
        if self.bridge:
            try:
                self.bridge.play_sound("startup")
            except Exception:
                pass
            self.bridge.poll()

    def on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None:
        """Propagates theme change events to the desktop and panels."""
        if self.desktop and hasattr(self.desktop, "toggle_theme"):
            target_mode = "light" if theme_mode == ThemeMode.LIGHT else "dark"
            if self.shell_theme and self.shell_theme.mode != target_mode:
                self.desktop.toggle_theme()

    def on_locale_changed(self, locale_code: str) -> None:
        """Handles dynamic language changes across shell elements."""
        if is_rtl():
            QApplication.setLayoutDirection(Qt.RightToLeft)
        else:
            QApplication.setLayoutDirection(Qt.LeftToRight)
        if self.desktop and hasattr(self.desktop, "_on_language_changed"):
            self.desktop._on_language_changed(locale_code)
