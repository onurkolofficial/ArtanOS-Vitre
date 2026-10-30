# -*- coding: utf-8 -*-
"""
Vitre System Manager - Application Lifecycle Implementation (VitreSysmanApp)
Native Artan OS system manager and hardware performance monitor powered by VitreApplication.
"""

import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_sysman.core.constants import (
    APP_ID, APP_VERSION, ALL_TABS, VALID_INTERVALS,
    TAB_APPS, TAB_PROCESSES, TAB_SYSTEM, TAB_SERVICES, TAB_STARTUP, TAB_SETTINGS,
    DEFAULT_INTERVAL
)


class VitreSysmanApp(VitreApplication):
    """
    Native Vitre System Manager Application Lifecycle Controller.
    Features:
    - Single-instance enforcement (single_instance=True)
    - State persistence (active tab, telemetry update interval)
    - Automated window geometry management and IPC argument forwarding
    - Deep integration with Vitre UI design system
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("System Manager"),
            icon="sysman",
            version=APP_VERSION,
            single_instance=True,
            default_settings={
                "active_tab": TAB_APPS,
                "interval_sec": DEFAULT_INTERVAL,
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom --tab and --interval CLI arguments."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--tab",
            choices=ALL_TABS,
            default=None,
            help=_("Initial tab to display (apps, processes, system, services, startup, settings)")
        )
        parser.add_argument(
            "--interval",
            type=float,
            choices=VALID_INTERVALS,
            default=None,
            help=_("Metrics update interval in seconds (1.0, 3.0, 5.0, 10.0)")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreSysmanWindow."""
        from src.vitre_sysman.window import VitreSysmanWindow
        return VitreSysmanWindow()

    def on_start(self) -> None:
        """Configures initial tab and update interval from CLI args or persistent settings."""
        if not hasattr(self.main_window, "content_widget"):
            return

        cw = self.main_window.content_widget

        # 1. Active Tab: CLI argument takes precedence over settings
        target_tab = None
        if self._parsed_args and getattr(self._parsed_args, "tab", None):
            target_tab = self._parsed_args.tab
        if not target_tab:
            target_tab = self.settings.get("active_tab", TAB_APPS)

        if target_tab in ALL_TABS:
            cw.set_active_tab(target_tab)

        # 2. Update Interval: CLI argument takes precedence over settings
        target_interval = None
        if self._parsed_args and getattr(self._parsed_args, "interval", None) is not None:
            target_interval = self._parsed_args.interval
        if target_interval is None:
            target_interval = float(self.settings.get("interval_sec", DEFAULT_INTERVAL))

        if target_interval in VALID_INTERVALS:
            cw.set_update_interval(target_interval)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings existing sysman window to front and switches tab / interval if requested."""
        super().on_new_instance(args, cwd)
        if not hasattr(self.main_window, "content_widget"):
            return

        cw = self.main_window.content_widget

        for i, arg in enumerate(args):
            # Parse --tab
            if arg == "--tab" and i + 1 < len(args):
                tab_name = args[i + 1].lower()
                if tab_name in ALL_TABS:
                    cw.set_active_tab(tab_name)
            elif arg.startswith("--tab="):
                tab_name = arg.split("=", 1)[1].lower()
                if tab_name in ALL_TABS:
                    cw.set_active_tab(tab_name)

            # Parse --interval
            if arg == "--interval" and i + 1 < len(args):
                try:
                    interval_val = float(args[i + 1])
                    if interval_val in VALID_INTERVALS:
                        cw.set_update_interval(interval_val)
                except (ValueError, TypeError):
                    pass
            elif arg.startswith("--interval="):
                try:
                    interval_val = float(arg.split("=", 1)[1])
                    if interval_val in VALID_INTERVALS:
                        cw.set_update_interval(interval_val)
                except (ValueError, TypeError):
                    pass

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists active tab and telemetry sample interval."""
        if hasattr(self.main_window, "content_widget"):
            cw = self.main_window.content_widget
            active_tab = getattr(cw, "current_tab", TAB_APPS)
            interval_sec = getattr(cw, "current_interval", DEFAULT_INTERVAL)

            state_dict["active_tab"] = active_tab
            state_dict["interval_sec"] = interval_sec

            self.settings.set("active_tab", active_tab, auto_save=False)
            self.settings.set("interval_sec", interval_sec, auto_save=True)

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous active tab and sample interval."""
        if hasattr(self.main_window, "content_widget"):
            cw = self.main_window.content_widget
            saved_tab = state_dict.get("active_tab")
            if saved_tab in ALL_TABS:
                cw.set_active_tab(saved_tab)

            saved_interval = state_dict.get("interval_sec")
            if saved_interval in VALID_INTERVALS:
                cw.set_update_interval(float(saved_interval))


__all__ = ["VitreSysmanApp", "APP_ID", "ALL_TABS", "VALID_INTERVALS"]
