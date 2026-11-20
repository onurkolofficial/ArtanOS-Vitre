# -*- coding: utf-8 -*-
"""
Vitre Settings - Application Lifecycle Framework (SettingsApp)
Native ArtanOS Control Center & Settings Application powered by VitreApplication.
"""

import sys
import os
import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication, ThemeMode, VitrePalette
from src.vitre_settings.core.constants import (
    APP_ID, APP_VERSION, APP_TITLE, ALL_TABS, TAB_HOME, TAB_APPS
)
from src.vitre_settings.window import SettingsWindow


def print_cli_summary():
    """Print quick system stats to standard output."""
    from src.vitre_shell.services.system_info import system_info_service
    from src.vitre_shell.services.wallpaper_service import wallpaper_service
    from src.vitre_shell.services.audio import audio_service
    from src.vitre_shell.services.network import network_service

    print("=" * 60)
    print("  ArtanOS Kontrol Merkezi & Sistem Ayarları")
    print("=" * 60)
    stats = system_info_service.get_stats()
    print(f"İşletim Sistemi : {stats['os_name']}")
    print(f"Kernel Sürümü   : {stats['kernel']}")
    print(f"Hostname        : {stats['hostname']}")
    print(f"Bellek Kullanımı: {stats['mem_used_mb']}MB / {stats['mem_total_mb']}MB (%{stats['mem_percent']})")
    print(f"Çalışma Süresi  : {stats['uptime']}")
    print("-" * 60)
    print(f"Aktif Duvar Kağıdı: {wallpaper_service.current_wallpaper}")
    print(f"Ses Seviyesi      : %{audio_service.volume} (Mute: {audio_service.is_muted})")
    print(f"Ağ Bağlantısı     : {network_service.ssid} (Wi-Fi: {network_service.wifi_enabled})")
    print("=" * 60)


class SettingsApp(VitreApplication):
    """
    Native Vitre Settings Application Lifecycle Controller.
    Features:
    - Single-instance enforcement (single_instance=True)
    - State persistence (last open tab, geometry)
    - IPC argument forwarding (--tab, --app)
    - Deep integration with Vitre UI design system
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Settings"),
            icon="settings",
            version=APP_VERSION,
            single_instance=True,
            default_settings={
                "active_tab": TAB_HOME,
            },
            parent=parent
        )
        self._target_tab = None
        self._target_app = None

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom --tab, --app, and --cli CLI arguments."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "-t", "--tab",
            choices=ALL_TABS,
            default=None,
            help=_("Initial tab to display (home, network, bluetooth, appearance, display, sound, power...)")
        )
        parser.add_argument(
            "--app",
            default=None,
            help=_("Target application ID to open directly in application details")
        )
        parser.add_argument(
            "--cli",
            action="store_true",
            help=_("Print system status summary in terminal and exit")
        )
        return parser

    def on_init(self) -> None:
        """Inspects CLI flags before window creation and resets persisted tab to Home."""
        super().on_init()
        try:
            self.settings.set("active_tab", TAB_HOME, auto_save=False)
            saved_session = self.settings.get("app_session_state")
            if isinstance(saved_session, dict) and "active_tab" in saved_session:
                saved_session = dict(saved_session)
                saved_session["active_tab"] = TAB_HOME
                self.settings.set("app_session_state", saved_session, auto_save=False)
        except Exception:
            pass
        if hasattr(self, "_parsed_args") and self._parsed_args:
            if getattr(self._parsed_args, "cli", False):
                print_cli_summary()
                sys.exit(0)
            if getattr(self._parsed_args, "app", None):
                self._target_app = self._parsed_args.app
                self._target_tab = TAB_APPS
            elif getattr(self._parsed_args, "tab", None):
                self._target_tab = self._parsed_args.tab

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone SettingsWindow (always starting on Home unless CLI flag given)."""
        start_tab = self._target_tab or TAB_HOME
        window = SettingsWindow(
            start_tab=start_tab,
            app_id=self._target_app
        )
        return window

    def on_start(self) -> None:
        """Selects target tab or application detail (defaults to Home on every fresh launch)."""
        super().on_start()
        if not hasattr(self, "main_window") or not self.main_window:
            return

        if self._target_app:
            self.main_window.open_app_detail(self._target_app)
        elif self._target_tab:
            self.main_window.navigate_to(self._target_tab)
        else:
            self.main_window.navigate_to(TAB_HOME)
            ctrl = getattr(self.main_window, "controller", None)
            if ctrl is not None:
                ctrl._history = [TAB_HOME]
                ctrl._history_index = 0
                if hasattr(self.main_window, "_on_history_changed"):
                    self.main_window._on_history_changed(False, False)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Handles incoming IPC arguments forwarded from subsequent process launches."""
        super().on_new_instance(args, cwd)
        if not hasattr(self, "main_window") or not self.main_window:
            return

        # Bring window forward
        self.activate_main_window()

        # Parse forwarded arguments
        try:
            sub_p = argparse.ArgumentParser()
            sub_p.add_argument("-t", "--tab", choices=ALL_TABS, default=None)
            sub_p.add_argument("--app", default=None)
            parsed, _ = sub_p.parse_known_args(args)
            if parsed.app:
                self.main_window.open_app_detail(parsed.app)
            elif parsed.tab:
                self.main_window.navigate_to(parsed.tab)
        except Exception as e:
            print(f"[SettingsApp] Error handling forwarded instance args: {e}", file=sys.stderr)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists active tab and window session state before shutdown."""
        super().on_save_state(state_dict)
        if hasattr(self, "main_window") and self.main_window and hasattr(self.main_window, "content_widget"):
            curr = getattr(self.main_window.content_widget, "current_tab", TAB_HOME)
            state_dict["active_tab"] = curr
            self.settings.set("active_tab", curr, auto_save=True)

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous active tab on cold start if not overridden by CLI flags."""
        super().on_restore_state(state_dict)
        if not self._target_tab and not self._target_app:
            saved_tab = state_dict.get("active_tab")
            if saved_tab and hasattr(self, "main_window") and self.main_window:
                self.main_window.navigate_to(saved_tab)

    def on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None:
        """Propagates theme change events directly to the SettingsWindow."""
        super().on_theme_changed(theme_mode, palette)
        if hasattr(self, "main_window") and self.main_window and hasattr(self.main_window, "apply_palette"):
            self.main_window.apply_palette(palette)

    def on_locale_changed(self, locale_code: str) -> None:
        """Propagates system locale change events to dynamic retranslation."""
        super().on_locale_changed(locale_code)
        if hasattr(self, "main_window") and self.main_window and hasattr(self.main_window, "retranslate_ui"):
            self.main_window.retranslate_ui()


__all__ = ["SettingsApp", "print_cli_summary"]
