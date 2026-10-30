# -*- coding: utf-8 -*-
"""
Vitre Clock - Application Lifecycle Implementation (VitreClockApp)
Standardized native Artan OS clock application powered by VitreApplication.
"""

import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_clock.core.constants import (
    APP_ID, APP_VERSION, TAB_CLOCK, ALL_TABS, MODE_BOTH
)
from src.vitre_clock.window import VitreClockWindow


class VitreClockApp(VitreApplication):
    """
    Native Vitre Clock Application Lifecycle Controller.
    Features:
    - Multi-instance clock support (single_instance=False)
    - State persistence (active tab, clock display mode, timer settings)
    - Automated window geometry management
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=_("Clock"),
            icon="clock",
            version=APP_VERSION,
            single_instance=False,
            default_settings={
                "active_tab": TAB_CLOCK,
                "clock_display_mode": MODE_BOTH,
                "last_timer_seconds": 300,
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom --tab CLI parameter."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--tab",
            choices=ALL_TABS,
            default=None,
            help=_("Initial tab to display (clock, alarm, stopwatch, timer)")
        )
        return parser

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreClockWindow."""
        return VitreClockWindow()

    def on_start(self) -> None:
        """Configures initial tab from CLI args or persistent settings."""
        if not isinstance(self.main_window, VitreClockWindow):
            return

        target_tab = None
        # 1. Highest precedence: CLI argument (--tab)
        if self._parsed_args and getattr(self._parsed_args, "tab", None):
            target_tab = self._parsed_args.tab

        # 2. Settings fallback
        if not target_tab:
            target_tab = self.settings.get("active_tab", TAB_CLOCK)

        if target_tab in ALL_TABS:
            self.main_window.content_widget.set_tab(target_tab)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings existing clock window to front and updates tab if requested."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreClockWindow):
            return

        for i, arg in enumerate(args):
            if arg == "--tab" and i + 1 < len(args):
                tab_name = args[i + 1].lower()
                if tab_name in ALL_TABS:
                    self.main_window.content_widget.set_tab(tab_name)
            elif arg.startswith("--tab="):
                tab_name = arg.split("=", 1)[1].lower()
                if tab_name in ALL_TABS:
                    self.main_window.content_widget.set_tab(tab_name)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists active tab, clock display mode, and timer settings."""
        if isinstance(self.main_window, VitreClockWindow) and hasattr(self.main_window, "controller"):
            ctrl = self.main_window.controller
            tab = ctrl.current_tab
            mode = ctrl.display_mode
            last_timer = ctrl.timer_controller.total_seconds

            state_dict["active_tab"] = tab
            state_dict["clock_display_mode"] = mode
            state_dict["last_timer_seconds"] = last_timer

            self.settings.set("active_tab", tab, auto_save=False)
            self.settings.set("clock_display_mode", mode, auto_save=False)
            self.settings.set("last_timer_seconds", last_timer, auto_save=True)

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous active tab and clock display mode."""
        if isinstance(self.main_window, VitreClockWindow) and hasattr(self.main_window, "controller"):
            ctrl = self.main_window.controller
            saved_tab = state_dict.get("active_tab")
            if saved_tab in ALL_TABS:
                self.main_window.content_widget.set_tab(saved_tab)

            saved_mode = state_dict.get("clock_display_mode")
            if saved_mode in (MODE_BOTH, "analog", "digital"):
                ctrl.set_display_mode(saved_mode)


__all__ = ["VitreClockApp"]
