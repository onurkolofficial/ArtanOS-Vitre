# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Terminal Lifecycle & UI Integration Verification.
Verifies:
- VitreTerminalApp instantiation, lifecycle state transitions and hooks
- CLI argument parsing (-e, --working-directory, -t/--title)
- VitreTerminalWindow creation, header bar tab mounting, and shortcuts
- create_terminal_widget factory for desktop embedding
- Theme & locale responsiveness
"""

import sys
import os
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import VitreWindow, ThemeMode, DARK_PALETTE, LIGHT_PALETTE, LifecycleState
from src.vitre_terminal import (
    VitreTerminalApp, VitreTerminalWindow,
    create_terminal_widget, TerminalController, TerminalMainView, TerminalSettingsView
)
from src.vitre_terminal.core import APP_ID, APP_VERSION


class TestTerminalLifecycle(unittest.TestCase):
    """Verifies VitreTerminalApp lifecycle and window integration."""

    def setUp(self):
        self.terminal_app = VitreTerminalApp()

    def test_app_initialization(self):
        self.assertEqual(self.terminal_app.app_id, APP_ID)
        self.assertEqual(self.terminal_app.version, APP_VERSION)
        self.assertFalse(self.terminal_app.single_instance_enabled, "Terminal must allow multiple instances")
        self.assertEqual(self.terminal_app.state, LifecycleState.INITIALIZING)

    def test_cli_argument_parsing(self):
        # 1. Custom command via -e
        args = self.terminal_app.parse_arguments(["vitre-terminal", "-e", "top"])
        self.assertEqual(args.command, "top")

        # 2. Working directory via --working-directory
        args2 = self.terminal_app.parse_arguments(["vitre-terminal", "--working-directory", "/var/log"])
        self.assertEqual(args2.working_dir, "/var/log")

        # 3. Custom title via -t
        args3 = self.terminal_app.parse_arguments(["vitre-terminal", "-t", "Build Logs"])
        self.assertEqual(args3.title, "Build Logs")

        # 4. Positional fallback arguments
        args4 = self.terminal_app.parse_arguments(["vitre-terminal", "htop", "--delay", "10"])
        self.assertIn("htop", args4.files)

    def test_window_creation_and_widgets(self):
        win = self.terminal_app.create_main_window()
        self.assertIsInstance(win, VitreTerminalWindow)
        self.assertIsInstance(win, VitreWindow)

        # Verify HeaderBar center widget is the VitreTabBar
        center_w = win.header_bar.center_layout.itemAt(0).widget()
        self.assertIsNotNone(center_w)
        self.assertEqual(center_w, win.tab_view.tab_bar)

        # Verify Main View & Controller
        self.assertIsInstance(win.main_view, TerminalMainView)
        self.assertIsInstance(win.controller, TerminalController)
        self.assertGreaterEqual(win.tab_view.tab_bar.count(), 1)

        # Verify Inline Settings View Navigation
        self.assertIsInstance(win.settings_view, TerminalSettingsView)
        self.assertEqual(win.stack.currentWidget(), win.main_view)

        # Switch to settings
        win.show_settings()
        self.assertEqual(win.stack.currentWidget(), win.settings_view)

        # Switch back to terminal
        win.show_terminal()
        self.assertEqual(win.stack.currentWidget(), win.main_view)

        # Toggle settings
        win.toggle_settings()
        self.assertEqual(win.stack.currentWidget(), win.settings_view)
        win.toggle_settings()
        self.assertEqual(win.stack.currentWidget(), win.main_view)

        win.close()

    def test_create_terminal_widget_factory(self):
        widget = create_terminal_widget(initial_dir="/tmp", start_command="echo hello")
        self.assertIsNotNone(widget)
        self.assertTrue(hasattr(widget, "tab_bar"))
        self.assertGreaterEqual(widget.tab_bar.count(), 1)

    def test_theme_and_locale_hooks(self):
        win = self.terminal_app.create_main_window()
        self.terminal_app.set_main_window(win)

        # Theme change hook
        self.terminal_app.on_theme_changed(ThemeMode.DARK, DARK_PALETTE)
        self.terminal_app.on_theme_changed(ThemeMode.LIGHT, LIGHT_PALETTE)

        # Locale change hook
        self.terminal_app.on_locale_changed("tr")
        self.terminal_app.on_locale_changed("en")

        win.close()

    def test_save_and_terminate_hooks(self):
        win = self.terminal_app.create_main_window()
        self.terminal_app.set_main_window(win)

        state = {}
        self.terminal_app.on_save_state(state)
        self.assertIn("tabs", state)

        # Termination hook
        self.terminal_app.on_terminate()
        win.close()


if __name__ == "__main__":
    unittest.main()
