# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Dialog Integration across migrated applications:
- Vitre Notepad (VitreFileDialog, VitreMessageBox, VitreInputDialog for Go to Line, Insert Link, Tab Rename)
- Vitre DebInstaller (VitreFileDialog for browsing, VitreMessageBox for removal confirmation)
- Vitre Terminal (VitreInputDialog for Tab Rename)
- Vitre Settings (VitreInputDialog for Wi-Fi password prompt, VitreMessageBox for user management)
"""

import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile

from PySide6.QtWidgets import QApplication, QWidget, QLineEdit, QDialog
from PySide6.QtCore import Qt, QTimer

from src.vitre_ui import (
    VitreTheme, VitrePalette,
    VitreDialog, VitreMessageBox, VitreInputDialog, VitrePromptDialog, VitreFileDialog
)
from src.vitre_ui.core.theme import ThemeMode
from src.vitre_notepad.window import VitreNotepadWindow
from src.vitre_notepad.layouts.editor import NotepadEditor
from src.vitre_debinstaller.window import VitreDebInstallerWindow
from src.vitre_debinstaller.data.storage.installer_storage import DebInstallerStorage
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_terminal.widgets.tab_bar import VitreTabBar


class TestAppDialogIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.theme = VitreTheme.current() or VitrePalette(
            mode=ThemeMode.DARK,
            accent="#38bdf8",
            surface="rgba(15, 23, 42, 0.75)",
            border="rgba(255, 255, 255, 0.12)"
        )

    def test_notepad_goto_line_prompt(self):
        """Verifies NotepadEditor.prompt_goto_line uses VitreInputDialog and jumps to line."""
        editor = NotepadEditor(is_dark=True)
        editor.setPlainText("Line 1\nLine 2\nLine 3\nLine 4\nLine 5")

        with patch.object(VitreInputDialog, "getInt", return_value=(4, True)) as mock_get_int:
            editor.prompt_goto_line()
            mock_get_int.assert_called_once()
            cursor = editor.textCursor()
            self.assertEqual(cursor.blockNumber(), 3)  # 0-indexed block 3 = Line 4

        editor.deleteLater()

    def test_notepad_insert_link_prompt(self):
        """Verifies NotepadEditor.prompt_insert_link uses VitreInputDialog and inserts markdown link."""
        editor = NotepadEditor(is_dark=True)
        editor.setPlainText("Check this out")
        cursor = editor.textCursor()
        cursor.setPosition(0)
        cursor.setPosition(5, cursor.MoveMode.KeepAnchor)  # select "Check"
        editor.setTextCursor(cursor)

        with patch.object(VitreInputDialog, "getText", return_value=("https://artanlinux.org", True)) as mock_get_text:
            editor.prompt_insert_link()
            mock_get_text.assert_called_once()
            self.assertIn("[Check](https://artanlinux.org)", editor.toPlainText())

        editor.deleteLater()

    def test_notepad_tab_rename_prompt(self):
        """Verifies VitreTabItem.prompt_rename_tab updates title via VitreInputDialog."""
        win = VitreNotepadWindow()
        main_view = win.content_widget
        page = main_view.current_page
        self.assertIsNotNone(page)

        tab_item = main_view.tab_bar._tabs[0]
        self.assertTrue("txt" in tab_item.title.lower())

        with patch.object(VitreInputDialog, "getText", return_value=("MyNotes.md", True)) as mock_get_text:
            tab_item.prompt_rename_tab()
            mock_get_text.assert_called_once()
            self.assertEqual(tab_item.title, "MyNotes.md")

        win.close()
        win.deleteLater()

    def test_notepad_unsaved_save_discard_cancel_dialog(self):
        """Verifies Notepad confirmation dialog prompts via VitreMessageBox.save_discard_cancel."""
        win = VitreNotepadWindow()
        main_view = win.content_widget
        page = main_view.current_page
        page.editor.setPlainText("Unsaved content modifications")
        self.assertTrue(page.is_modified)

        # 1. Cancel returns False (aborts closing)
        with patch.object(VitreMessageBox, "save_discard_cancel", return_value=VitreMessageBox.Cancel):
            self.assertFalse(main_view._confirm_save_page(page))

        # 2. Discard returns True (proceeds without saving)
        with patch.object(VitreMessageBox, "save_discard_cancel", return_value=VitreMessageBox.Discard):
            self.assertTrue(main_view._confirm_save_page(page))

        # Mark saved before closing to prevent prompt inside win.close()
        page.editor.document().setModified(False)
        page._is_modified = False

        win.close()
        win.deleteLater()

    def test_debinstaller_removal_confirmation_dialog(self):
        """Verifies DebPackageDetailsView uses VitreMessageBox.question for removal confirmation."""
        temp_dir = tempfile.TemporaryDirectory()
        cfg_path = Path(temp_dir.name) / "test_deb.json"
        storage = DebInstallerStorage(config_path=cfg_path)
        storage.set("confirm_removal", True)

        win = VitreDebInstallerWindow(storage=storage)
        details_view = win.content_widget.package_view
        pkg = DebPackage(
            file_path=Path("/tmp/sample_1.0_amd64.deb"),
            package_name="sample-pkg",
            version="1.0",
            architecture="amd64",
            file_size_bytes=1024
        )
        details_view.set_package(pkg)
        details_view.controller = MagicMock()

        # 1. User clicks No -> remove is NOT started
        with patch.object(VitreMessageBox, "question", return_value=VitreMessageBox.No) as mock_q:
            details_view._on_remove_action()
            mock_q.assert_called_once()
            details_view.controller.start_remove.assert_not_called()

        # 2. User clicks Yes -> remove IS started
        with patch.object(VitreMessageBox, "question", return_value=VitreMessageBox.Yes) as mock_q:
            details_view._on_remove_action()
            details_view.controller.start_remove.assert_called_once()

        win.close()
        win.deleteLater()
        temp_dir.cleanup()

    def test_debinstaller_browse_file_dialog(self):
        """Verifies DropZoneView and MainView invoke VitreFileDialog.getOpenFileName."""
        temp_dir = tempfile.TemporaryDirectory()
        cfg_path = Path(temp_dir.name) / "test_deb.json"
        storage = DebInstallerStorage(config_path=cfg_path)
        win = VitreDebInstallerWindow(storage=storage)
        main_view = win.content_widget

        fake_path = "/home/user/Downloads/test_pkg.deb"
        with patch.object(VitreFileDialog, "getOpenFileName", return_value=(fake_path, "*.deb")) as mock_fd:
            main_view._on_browse_file()
            mock_fd.assert_called_once()

        win.close()
        win.deleteLater()
        temp_dir.cleanup()

    def test_terminal_tab_rename_dialog(self):
        """Verifies VitreTabBar uses VitreInputDialog.getText."""
        tab_bar = VitreTabBar()
        tab_bar.add_tab("tab-1", "Terminal 1")

        with patch.object(VitreInputDialog, "getText", return_value=("Build Server", True)) as mock_prompt:
            tab_bar._prompt_rename("tab-1")
            mock_prompt.assert_called_once()
            self.assertEqual(tab_bar.tabs[0]._title, "Build Server")

        tab_bar.deleteLater()

    def test_vitre_file_dialog_open_file_names(self):
        """Verifies VitreFileDialog.getOpenFileNames returns list of selected file paths."""
        parent = QWidget()
        def auto_accept():
            for top in QApplication.topLevelWidgets():
                if isinstance(top, VitreFileDialog):
                    top.selected_path = "/home/user/document.txt"
                    top.accept()
        QTimer.singleShot(30, auto_accept)
        paths, filt = VitreFileDialog.getOpenFileNames(parent, "Open Files")
        self.assertEqual(paths, ["/home/user/document.txt"])
        parent.deleteLater()


if __name__ == "__main__":
    unittest.main()
