# -*- coding: utf-8 -*-
"""
Tests for:
1. Vitre Notepad opening document files passed from File Manager / Desktop / CLI.
2. Vitre Notepad running with Administrator elevation (badge, title tag).
3. FileOperations.open_item and open_with forwarding as_admin to launched apps.
"""

import os
import sys
import tempfile
import shutil
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication

from src.vitre_notepad.app import VitreNotepadApp
from src.vitre_notepad.window import VitreNotepadWindow
from src.vitre_files.core.operations import FileOperations
from src.vitre_ui.dialogs.open_with import OpenWithDialog
from src.vitre_shell.services import toplevel_apps


class TestNotepadOpenAndAdmin(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.test_file = self.temp_dir / "Test Document with Spaces.txt"
        self.test_file.write_text("Hello Vitre Notepad Content!", encoding="utf-8")

    def tearDown(self):
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_notepad_app_opens_file_from_positional_arg(self):
        """Verifies VitreNotepadApp opens file specified as positional CLI argument."""
        app = VitreNotepadApp()
        app.parse_arguments(["vitre-notepad", str(self.test_file)])
        self.assertIn(str(self.test_file), app._parsed_args.files)

        win = app.create_main_window()
        self.assertIsInstance(win, VitreNotepadWindow)
        cw = win.content_widget
        self.assertIsNotNone(cw.current_page)
        self.assertEqual(cw.current_page.current_path.resolve(), self.test_file.resolve())
        self.assertIn("Hello Vitre Notepad Content!", cw.current_page.editor.toPlainText())
        win.close()

    def test_notepad_app_opens_file_with_quotes(self):
        """Verifies VitreNotepadApp handles paths enclosed in quotes correctly."""
        app = VitreNotepadApp()
        quoted_path = f'"{self.test_file}"'
        app.parse_arguments(["vitre-notepad", quoted_path])

        win = app.create_main_window()
        cw = win.content_widget
        self.assertIsNotNone(cw.current_page)
        self.assertEqual(cw.current_page.current_path.resolve(), self.test_file.resolve())
        self.assertIn("Hello Vitre Notepad Content!", cw.current_page.editor.toPlainText())
        win.close()

    def test_notepad_app_on_open_file(self):
        """Verifies on_open_file loads the requested document into editor."""
        app = VitreNotepadApp()
        app.parse_arguments(["vitre-notepad"])
        win = app.create_main_window()
        app.set_main_window(win)

        app.on_open_file(str(self.test_file))
        cw = win.content_widget
        self.assertEqual(cw.current_page.current_path.resolve(), self.test_file.resolve())
        self.assertIn("Hello Vitre Notepad Content!", cw.current_page.editor.toPlainText())
        win.close()

    def test_notepad_admin_mode(self):
        """Verifies VitreNotepadWindow displays admin badge and title suffix when elevated."""
        # Non-admin window
        win_normal = VitreNotepadWindow(initial_path=self.test_file, as_admin=False)
        self.assertFalse(win_normal.is_admin)
        self.assertIsNone(win_normal.admin_badge)
        self.assertNotIn("[Administrator]", win_normal.windowTitle())
        self.assertNotIn("[Y\u00f6netici]", win_normal.windowTitle())
        win_normal.close()

        # Admin window
        win_admin = VitreNotepadWindow(initial_path=self.test_file, as_admin=True)
        self.assertTrue(win_admin.is_admin)
        self.assertIsNotNone(win_admin.admin_badge)
        self.assertTrue(any(tag in win_admin.windowTitle() for tag in ("[Administrator]", "[Y\u00f6netici]")))
        win_admin.close()

    def test_file_operations_open_item_inherits_admin(self):
        """Verifies FileOperations.open_item detects parent admin status and passes as_admin=True."""
        mock_parent = MagicMock(spec=[])
        mock_parent.is_admin = True
        mock_parent.window = MagicMock(return_value=mock_parent)

        mock_bridge = MagicMock()
        mock_bridge.launch_app.return_value = True

        # open_item with mock bridge
        with patch.object(FileOperations, "get_file_association", return_value="vitre-notepad"):
            FileOperations.open_item(self.test_file, bridge=mock_bridge, parent=mock_parent)

        mock_bridge.launch_app.assert_called_once()
        call_args, call_kwargs = mock_bridge.launch_app.call_args
        self.assertTrue(call_kwargs.get("as_admin"))
        self.assertIn("vitre-notepad", call_args[0])

    def test_toplevel_launch_admin_env(self):
        """Verifies toplevel_apps.launch passes VITRE_ADMIN=1 and --as-admin."""
        with patch("subprocess.Popen") as mock_popen:
            toplevel_apps.launch("vitre-notepad", [str(self.test_file)], as_admin=True)

        self.assertTrue(mock_popen.called)
        cmd = mock_popen.call_args[0][0]
        env = mock_popen.call_args[1].get("env", {})

        self.assertIn("--as-admin", cmd)
        self.assertEqual(env.get("VITRE_ADMIN"), "1")
        self.assertEqual(env.get("ARTAN_ADMIN"), "1")


if __name__ == "__main__":
    unittest.main()
