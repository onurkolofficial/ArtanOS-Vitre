# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Files Lifecycle & Application Architecture Verification.
Verifies that:
- VitreFilesApp inherits from VitreApplication cleanly
- CLI argument parsing for paths and view flags
- State saving and restoration preserves view mode and icon size
- Multi-instance IPC forwards arguments and opens a new tab
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_files.app import VitreFilesApp
from src.vitre_files.window import VitreFilesWindow
from src.vitre_files.core.constants import ViewMode, IconSize


class TestVitreFilesLifecycle(unittest.TestCase):
    """Verifies the architecture and lifecycle integration of VitreFilesApp."""

    def setUp(self):
        self.files_app = VitreFilesApp()
        self.files_app.settings.reset_to_defaults(auto_save=False)

    def test_app_instantiation(self):
        self.assertEqual(self.files_app.app_id, "vitre-files")
        self.assertTrue(self.files_app.single_instance_enabled)

    def test_cli_parsing(self):
        args1 = self.files_app.parse_arguments(["vitre-files", "/tmp"])
        self.assertEqual(args1.dir_path, "/tmp")

        args2 = self.files_app.parse_arguments(["vitre-files", "--path", "/home", "--show-hidden"])
        self.assertEqual(args2.named_path, "/home")
        self.assertTrue(args2.cli_show_hidden)

    def test_window_creation(self):
        win = self.files_app.create_main_window()
        self.assertIsInstance(win, VitreFilesWindow)
        win.close()
        win.deleteLater()

    def test_state_persistence(self):
        win = self.files_app.create_main_window()
        self.files_app.set_main_window(win)

        cw = win.content_widget
        cw.set_view_mode(ViewMode.LIST)
        cw.set_icon_size(IconSize.LARGE)
        cw.toolbar.set_show_hidden(True)
        if cw.service:
            cw.service.set_show_hidden(True)

        state = {}
        self.files_app.on_save_state(state)
        self.assertEqual(state.get("files.view_mode"), "list")
        self.assertEqual(state.get("files.icon_size"), "large")
        self.assertTrue(state.get("files.show_hidden"))

        # Restore on fresh window
        win2 = self.files_app.create_main_window()
        self.files_app.set_main_window(win2)
        self.files_app.on_restore_state(state)

        self.assertEqual(win2.content_widget.service.view_mode, ViewMode.LIST)
        self.assertEqual(win2.content_widget._current_icon_size, IconSize.LARGE)
        self.assertTrue(win2.content_widget.service.show_hidden)

        win.close()
        win.deleteLater()
        win2.close()
        win2.deleteLater()

    def test_new_instance_tab_creation(self):
        win = self.files_app.create_main_window()
        self.files_app.set_main_window(win)
        cw = win.content_widget

        initial_tab_count = len(cw._tabs)
        self.assertGreaterEqual(initial_tab_count, 1)

        # Forward new instance with home directory
        self.files_app.on_new_instance([str(Path.home())], str(PROJECT_ROOT))
        self.assertEqual(len(cw._tabs), initial_tab_count + 1)

        win.close()
        win.deleteLater()


if __name__ == "__main__":
    unittest.main()

