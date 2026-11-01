# -*- coding: utf-8 -*-
"""
Tests for Vitre Files Administrator Navigation and In-Place Window Elevation.
Verifies:
1. Double-clicking / navigating into restricted folders (/root) succeeds when in Admin mode.
2. Clicking "Yönetici Olarak Aç" elevates the active window in-place without spawning a new window.
3. Proper admin badge and title updates on in-place elevation.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QWidget, QStackedWidget
from PySide6.QtCore import Qt

# Ensure QApplication exists for Qt tests
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.i18n import _
from src.vitre_files.core.services import FileSystemService, FileInfo
from src.vitre_files.views.main_view import FilesMainView
from src.vitre_files.window import VitreFilesWindow


class TestFilesAdminNavigation(unittest.TestCase):
    def setUp(self):
        self.orig_vitre_admin = os.environ.get("VITRE_ADMIN")
        self.orig_artan_admin = os.environ.get("ARTAN_ADMIN")
        os.environ.pop("VITRE_ADMIN", None)
        os.environ.pop("ARTAN_ADMIN", None)

    def tearDown(self):
        if self.orig_vitre_admin is not None:
            os.environ["VITRE_ADMIN"] = self.orig_vitre_admin
        else:
            os.environ.pop("VITRE_ADMIN", None)

        if self.orig_artan_admin is not None:
            os.environ["ARTAN_ADMIN"] = self.orig_artan_admin
        else:
            os.environ.pop("ARTAN_ADMIN", None)

    def test_service_admin_mode_detection(self):
        parent_widget = QWidget()
        parent_widget.is_admin = False
        service = FileSystemService(initial_path=Path.home(), parent=parent_widget)
        self.assertFalse(service._is_admin_mode())

        # 1. Environment variable VITRE_ADMIN=1
        os.environ["VITRE_ADMIN"] = "1"
        self.assertTrue(service._is_admin_mode())
        os.environ.pop("VITRE_ADMIN", None)

        # 2. Parent widget is_admin=True
        parent_widget.is_admin = True
        self.assertTrue(service._is_admin_mode())

    def test_navigate_to_restricted_folder_normal_vs_admin(self):
        """Restricted folder (like /root) should be rejected for regular user but accepted for admin."""
        parent_widget = QWidget()
        parent_widget.is_admin = False
        service = FileSystemService(initial_path=Path.home(), parent=parent_widget)

        denied_paths = []
        service.permission_denied.connect(denied_paths.append)

        dummy_target = Path.home() / "restricted_test_dir"

        # Mock target.exists() and is_dir() to True
        with patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "is_dir", return_value=True), \
             patch("os.access", return_value=False):

            # Non-admin: should be blocked
            success = service.navigate_to(dummy_target)
            self.assertFalse(success)
            self.assertEqual(len(denied_paths), 1)
            self.assertEqual(denied_paths[0].resolve(), dummy_target.resolve())
            self.assertTrue(service.last_permission_denied)

            # Now elevate parent to admin
            parent_widget.is_admin = True
            with patch.object(service, "refresh"):
                success_admin = service.navigate_to(dummy_target)
                self.assertTrue(success_admin)
                self.assertEqual(service.current_path.resolve(), dummy_target.resolve())
                self.assertFalse(service.last_permission_denied)

    def test_inplace_window_elevation_on_admin_open(self):
        """Clicking 'Open as Administrator' should elevate active window and open the denied folder in-place."""
        window = VitreFilesWindow(as_admin=False)
        main_view = window.content_widget

        self.assertFalse(window.is_admin)
        self.assertIsNone(window.admin_badge)

        test_root_path = Path("/root")

        # Simulate permission denied event on /root
        main_view._on_permission_denied(test_root_path)
        self.assertEqual(main_view._last_denied_path, test_root_path)
        self.assertEqual(main_view.main_stack.currentWidget(), main_view.admin_widget)

        # Mock successful admin authentication
        with patch.object(main_view, "_request_admin_auth", return_value=True), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "is_dir", return_value=True), \
             patch("os.access", return_value=False), \
             patch.object(main_view.service, "refresh"):

            main_view._open_current_as_admin()

            # Active window must now be elevated
            self.assertTrue(window.is_admin)
            self.assertTrue(main_view.is_admin)
            self.assertIsNotNone(window.admin_badge)
            self.assertTrue(_("Administrator") in window.windowTitle() or "Administrator" in window.windowTitle())

            # Target directory must have opened in the current service
            self.assertEqual(main_view.service.current_path.resolve(), test_root_path.resolve())
            self.assertIsNone(main_view._last_denied_path)

            # View stack should have switched back to file list (index 0)
            self.assertEqual(main_view.main_stack.currentIndex(), 0)

        window.close()

    def test_context_menu_open_folder_as_admin_elevates_inplace(self):
        """Right-clicking a folder and selecting 'Open as Administrator' elevates active window in-place."""
        window = VitreFilesWindow(as_admin=False)
        main_view = window.content_widget

        test_dir = Path("/etc/secret_folder")
        file_info = FileInfo(test_dir)
        file_info.is_dir = True

        with patch.object(main_view, "_request_admin_auth", return_value=True), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "is_dir", return_value=True), \
             patch("os.access", return_value=False), \
             patch.object(main_view.service, "refresh"):

            main_view._action_open_as_admin(file_info)

            # Window elevated in-place
            self.assertTrue(window.is_admin)
            self.assertEqual(main_view.service.current_path.resolve(), test_dir.resolve())
            self.assertEqual(main_view.main_stack.currentIndex(), 0)

        window.close()


if __name__ == "__main__":
    unittest.main()
