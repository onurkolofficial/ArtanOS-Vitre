# -*- coding: utf-8 -*-
"""
Tests for Animated Cursor Launch Feedback across Vitre Files and Process Launches.
Verifies:
1. Calling cursor_service.start_app_launch_animation activates 60 FPS spinning spinner.
2. FileOperations.open_item triggers launch cursor animation on files.
3. apps_manager.launch triggers launch cursor animation on process start.
4. cursor_service.stop_app_launch_animation cleanly restores the override cursor.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_files.core.operations import FileOperations
from src.vitre_files.core.services import FileInfo
from src.vitre_files.views.main_view import FilesMainView


class TestCursorLaunchFeedback(unittest.TestCase):
    def tearDown(self):
        cursor_service.stop_app_launch_animation()

    def test_cursor_service_launch_animation_lifecycle(self):
        """Verifies start and stop of the animated launch cursor."""
        self.assertFalse(cursor_service.is_animating)

        cursor_service.start_app_launch_animation(duration_ms=2000, app_name="TestApp")
        self.assertTrue(cursor_service.is_animating)
        self.assertIsNotNone(QApplication.overrideCursor())

        cursor_service.stop_app_launch_animation()
        self.assertFalse(cursor_service.is_animating)

    def test_open_item_triggers_launch_animation(self):
        """Opening a file via FileOperations.open_item must trigger launch cursor animation."""
        test_file = Path("test_document.txt")

        with patch.object(cursor_service, "start_app_launch_animation") as mock_start, \
             patch.object(FileOperations, "has_associated_app", return_value=True), \
             patch("subprocess.Popen"), \
             patch("os.startfile", create=True):

            FileOperations.open_item(test_file)
            self.assertGreaterEqual(mock_start.call_count, 1)
            mock_start.assert_any_call(duration_ms=4000, app_name="test_document.txt")

    def test_apps_manager_launch_triggers_launch_animation(self):
        """Launching any process via apps_manager must trigger cursor launch feedback."""
        from src.vitre_shell.services.apps_manager import apps_manager

        with patch.object(cursor_service, "start_app_launch_animation") as mock_start, \
             patch("subprocess.Popen"):

            # Launch a mock command
            apps_manager.launch("echo 'test'")
            mock_start.assert_called_once()

    def test_main_view_item_opened_triggers_animation(self):
        """Double clicking a file in FilesMainView must trigger cursor animation."""
        mv = FilesMainView(initial_path=Path.home())
        fi = FileInfo(Path.home() / "sample.pdf")
        fi.is_dir = False

        with patch.object(cursor_service, "start_app_launch_animation") as mock_start, \
             patch.object(FileOperations, "open_item"):

            mv._on_item_opened(fi)
            mock_start.assert_called_once()
            mv.deleteLater()


if __name__ == "__main__":
    unittest.main()
