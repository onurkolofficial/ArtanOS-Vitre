# -*- coding: utf-8 -*-
"""
Test Suite: Vitre System Manager Lifecycle & Application Architecture Verification.
Verifies that:
- VitreSysmanApp inherits from VitreApplication cleanly
- Single-instance mode is strictly enforced (single_instance=True)
- CLI argument parsing for custom --tab and --interval works
- State saving/restoration preserves active tab and sample interval
- Standalone VitreSysmanWindow scaffold integrates with the application
- IPC single-instance tab and interval switching behaves correctly
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_sysman.app import (
    VitreSysmanApp, APP_ID, ALL_TABS, VALID_INTERVALS,
    TAB_APPS, TAB_PROCESSES, TAB_SYSTEM, TAB_SERVICES, TAB_STARTUP, TAB_SETTINGS
)
from src.vitre_sysman.window import VitreSysmanWindow, SysmanContentWidget
from src.vitre_ui import VitreWindow


class TestVitreSysmanLifecycle(unittest.TestCase):
    """Verifies the architecture and lifecycle integration of VitreSysmanApp."""

    def test_sysman_app_instantiation(self):
        sysman_app = VitreSysmanApp()
        self.assertEqual(sysman_app.app_id, "vitre-sysman")
        self.assertTrue(sysman_app.single_instance_enabled)
        self.assertEqual(sysman_app.version, "1.0.0.202612")

    def test_cli_tab_and_interval_parsing(self):
        sysman_app = VitreSysmanApp()

        # Tab parsing
        for tab in ALL_TABS:
            args = sysman_app.parse_arguments(["vitre-sysman", "--tab", tab])
            self.assertEqual(args.tab, tab)

        # Interval parsing
        for interval in VALID_INTERVALS:
            args = sysman_app.parse_arguments(["vitre-sysman", "--interval", str(interval)])
            self.assertEqual(args.interval, interval)

        # Combined arguments
        args_combo = sysman_app.parse_arguments(["vitre-sysman", "--tab", "system", "--interval", "5.0"])
        self.assertEqual(args_combo.tab, "system")
        self.assertEqual(args_combo.interval, 5.0)

    def test_sysman_window_creation(self):
        sysman_app = VitreSysmanApp()
        win = VitreSysmanWindow(start_collector=False)
        self.assertIsInstance(win, VitreSysmanWindow)
        self.assertIsInstance(win, VitreWindow)
        self.assertEqual(win.app_id, "vitre-sysman")
        self.assertIsInstance(win.content_widget, SysmanContentWidget)
        win.content_widget.cleanup()

    def test_state_persistence(self):
        sysman_app = VitreSysmanApp()
        sysman_app.settings.reset_to_defaults(auto_save=False)

        win = VitreSysmanWindow(start_collector=False)
        sysman_app.set_main_window(win)

        # Set tab to 'services' and interval to 3.0s
        win.content_widget.set_active_tab(TAB_SERVICES)
        win.content_widget.set_update_interval(3.0)

        state = {}
        sysman_app.on_save_state(state)
        # App always persists the home (Apps) tab, not the last visited tab
        self.assertEqual(state.get("active_tab"), TAB_APPS)
        self.assertEqual(state.get("interval_sec"), 3.0)

        # Restore into another window -> always lands on Apps (home)
        win2 = VitreSysmanWindow(start_collector=False)
        sysman_app.set_main_window(win2)
        sysman_app.on_restore_state(state)

        self.assertEqual(win2.content_widget.current_tab, TAB_APPS)
        self.assertEqual(win2.content_widget.current_interval, 3.0)

        win.content_widget.cleanup()
        win2.content_widget.cleanup()

    def test_on_start_always_opens_apps_tab(self):
        """on_start must always open the Apps (home) tab, ignoring saved settings."""
        sysman_app = VitreSysmanApp()
        # Pretend the user last closed on Settings
        sysman_app.settings.set("active_tab", TAB_SETTINGS, auto_save=False)

        win = VitreSysmanWindow(start_collector=False)
        sysman_app.set_main_window(win)

        sysman_app.on_start()

        # Must be on Apps (home), not Settings
        self.assertEqual(win.content_widget.current_tab, TAB_APPS)

        win.content_widget.cleanup()

    def test_new_instance_ipc_forwarding(self):
        sysman_app = VitreSysmanApp()
        win = VitreSysmanWindow(start_collector=False)
        sysman_app.set_main_window(win)

        # Simulate second instance sending --tab startup --interval 5.0
        sysman_app.on_new_instance(["--tab", "startup", "--interval", "5.0"], cwd="")
        self.assertEqual(win.content_widget.current_tab, TAB_STARTUP)
        self.assertEqual(win.content_widget.current_interval, 5.0)

        # Simulate equals syntax: --tab=processes --interval=10.0
        sysman_app.on_new_instance(["--tab=processes", "--interval=10.0"], cwd="")
        self.assertEqual(win.content_widget.current_tab, TAB_PROCESSES)
        self.assertEqual(win.content_widget.current_interval, 10.0)

        win.content_widget.cleanup()


if __name__ == "__main__":
    unittest.main()
