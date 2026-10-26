# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Package Installer Application & Window Lifecycle Verification
Verifies:
- Window instantiation, titlebar setup, and Vitre UI content widget
- Main view navigation (Drop zone -> Package details -> Settings view)
- Settings toggle and back navigation
- Embedded factory function `create_debinstaller_widget` (vitre_shell compatibility)
- App lifecycle, CLI argument parsing, simulation mode, and IPC new-instance handling
"""

import os
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_debinstaller import (
    VitreDebInstallerApp, VitreDebInstallerWindow, DebInstallerWindow,
    create_debinstaller_widget, DebInstallerMainView, DebPackage
)
from src.vitre_debinstaller.data.storage.installer_storage import DebInstallerStorage
from tests.test_debinstaller_architecture import create_mock_deb


class TestDebInstallerWindowLifecycle(unittest.TestCase):
    """Verifies VitreDebInstallerWindow and MainView views interaction."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.deb_path = Path(self.temp_dir.name) / "lifecycle-pkg_1.0.0_all.deb"
        create_mock_deb(self.deb_path, pkg_name="lifecycle-pkg", version="1.0.0")

        self.config_path = Path(self.temp_dir.name) / "window_cfg.json"
        self.storage = DebInstallerStorage(config_path=self.config_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_window_initialization_empty(self):
        win = VitreDebInstallerWindow(storage=self.storage)
        self.assertIsNotNone(win)
        self.assertIsInstance(win.content_widget, DebInstallerMainView)
        self.assertEqual(win.stack.currentIndex(), 0)  # Drop zone by default
        self.assertIsNone(win.current_package)
        win.close()

    def test_window_initialization_with_package(self):
        win = VitreDebInstallerWindow(initial_deb_path=self.deb_path, storage=self.storage)
        self.assertEqual(win.stack.currentIndex(), 1)  # Package details page
        self.assertIsNotNone(win.current_package)
        self.assertEqual(win.current_package.package_name, "lifecycle-pkg")
        self.assertIn("lifecycle-pkg", win.windowTitle())
        win.close()

    def test_window_navigation_and_settings(self):
        win = VitreDebInstallerWindow(storage=self.storage)
        win.show()
        main_view = win.content_widget

        # 1. Start at Drop Zone
        self.assertEqual(main_view.stack.currentIndex(), 0)
        self.assertFalse(main_view.toolbar.isHidden())

        # 2. Load package -> Moves to Details view
        main_view.load_package(self.deb_path)
        self.assertEqual(main_view.stack.currentIndex(), 1)
        self.assertIsNotNone(main_view.current_package)
        self.assertFalse(main_view.toolbar.isHidden())

        # 3. Toggle Settings -> Moves to Settings view and hides toolbar for full-screen settings
        main_view.toggle_settings()
        self.assertEqual(main_view.stack.currentIndex(), 2)
        self.assertTrue(main_view.is_settings_open())
        self.assertTrue(main_view.toolbar.isHidden())

        # 4. Settings Back -> Returns to previous Details view and restores toolbar
        main_view._on_settings_back()
        self.assertEqual(main_view.stack.currentIndex(), 1)
        self.assertFalse(main_view.is_settings_open())
        self.assertFalse(main_view.toolbar.isHidden())

        # 5. Return to Drop Zone
        main_view._reset_to_drop_zone()
        self.assertEqual(main_view.stack.currentIndex(), 0)
        self.assertIsNone(main_view.current_package)
        self.assertFalse(main_view.toolbar.isHidden())

        win.close()

    def test_embedded_factory_compatibility(self):
        """Verifies create_debinstaller_widget for Vitre Window Manager integration."""
        widget = create_debinstaller_widget(initial_deb_path=self.deb_path)
        self.assertIsInstance(widget, DebInstallerMainView)
        self.assertEqual(widget.stack.currentIndex(), 1)
        self.assertEqual(widget.current_package.package_name, "lifecycle-pkg")

        # Container mock integration
        class MockContainer:
            def __init__(self):
                self.title = ""
            def set_title(self, t):
                self.title = t

        container = MockContainer()
        widget.attach_to_container(container)
        self.assertIn("lifecycle-pkg", container.title)

    def test_browse_file_dialog_execution(self):
        """Verifies that _on_browse_file and _on_browse_clicked execute without UnboundLocalError."""
        from unittest.mock import patch
        from src.vitre_ui import VitreFileDialog

        win = VitreDebInstallerWindow(storage=self.storage)
        main_view = win.content_widget

        # 1. MainView _on_browse_file with mock VitreFileDialog
        with patch.object(VitreFileDialog, "getOpenFileName", return_value=(str(self.deb_path), "Debian Packages (*.deb)")):
            main_view._on_browse_file()
            self.assertEqual(main_view.stack.currentIndex(), 1)
            self.assertEqual(main_view.current_package.package_name, "lifecycle-pkg")

        # 2. Reset and test DropZoneView _on_browse_clicked
        main_view._reset_to_drop_zone()
        with patch.object(VitreFileDialog, "getOpenFileName", return_value=(str(self.deb_path), "Debian Packages (*.deb)")):
            main_view.drop_zone._on_browse_clicked()
            self.assertEqual(main_view.stack.currentIndex(), 1)

        win.close()


class TestDebInstallerAppLifecycle(unittest.TestCase):
    """Verifies VitreDebInstallerApp single-instance, arguments and lifecycle."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.deb_path = Path(self.temp_dir.name) / "app-pkg_2.0.0_amd64.deb"
        create_mock_deb(self.deb_path, pkg_name="app-pkg", version="2.0.0")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_app_create_main_window_cli_args(self):
        installer_app = VitreDebInstallerApp()
        parser = installer_app._create_arg_parser()
        args = parser.parse_args([str(self.deb_path), "--simulate"])

        installer_app._parsed_args = args
        win = installer_app.create_main_window()

        self.assertIsInstance(win, VitreDebInstallerWindow)
        self.assertTrue(installer_app.storage.get("simulate_mode"))
        self.assertEqual(win.stack.currentIndex(), 1)
        self.assertEqual(win.current_package.package_name, "app-pkg")
        win.close()

    def test_app_on_new_instance_ipc(self):
        installer_app = VitreDebInstallerApp()
        win = installer_app.create_main_window()
        self.assertEqual(win.stack.currentIndex(), 0)

        # Simulate secondary process invocation with target deb file
        installer_app.on_new_instance([str(self.deb_path)], cwd=self.temp_dir.name)

        self.assertEqual(installer_app.main_window.stack.currentIndex(), 1)
        self.assertEqual(installer_app.main_window.current_package.package_name, "app-pkg")
        installer_app.main_window.close()


if __name__ == "__main__":
    unittest.main()
