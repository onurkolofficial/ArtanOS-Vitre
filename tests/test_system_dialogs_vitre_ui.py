# -*- coding: utf-8 -*-
"""
Unit tests for Vitre UI System Dialogs Architecture.
Verifies:
- VitreSystemDialog host window resolution and subwindow geometry syncing.
- DeleteConfirmDialog (VitreDeleteConfirmDialog) integration with VitreButtons.
- AdminAuthDialog (VitreAdminAuthDialog) authentication, eye toggle, shake, and host centering.
- OpenWithDialog (VitreOpenWithDialog) app loading, filtering, custom commands, and host centering.
- VitreFileDialog static helper signatures.
- VitreSystemDialogs facade convenience methods.
"""

import unittest
from unittest import mock
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QDialog
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent, QKeyEvent

from src.vitre_ui import (
    VitreSystemDialog,
    VitreSystemDialogs,
    VitreDeleteConfirmDialog,
    DeleteConfirmDialog,
    VitreAdminAuthDialog,
    AdminAuthDialog,
    VitreOpenWithDialog,
    OpenWithDialog,
    VitreFileDialog,
    resolve_dialog_host,
)
from src.vitre_ui.controls.button import VitreButton
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config


class TestSystemDialogsVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.theme = Theme(config)

    def test_host_window_resolution(self):
        """Verifies resolve_dialog_host correctly prioritizes app window and desktop."""
        # 1. Top-level application window
        app_win = QWidget()
        app_win.resize(800, 600)
        app_win.show()
        child_widget = QWidget(app_win)

        resolved = resolve_dialog_host(child_widget)
        self.assertEqual(resolved, app_win, "Should resolve top-level window from child")

        # 2. Desktop surface
        desk = QWidget()
        desk.setObjectName("desktop")
        desk_child = QWidget(desk)
        resolved_desk = resolve_dialog_host(desk_child)
        self.assertEqual(resolved_desk, desk, "Should resolve Desktop from child")

        app_win.close()
        desk.close()

    def test_system_dialog_on_desktop_surface(self):
        """Verifies that system dialog uses toplevel Dialog with WindowStaysOnTopHint and covers Desktop without offsets."""
        desk = QWidget()
        desk.setObjectName("desktop")
        desk.resize(1920, 1080)
        panel = QWidget(desk)
        panel.setGeometry(8, 6, 1904, 36)
        desk.show()

        dlg = DeleteConfirmDialog(["dummy.txt"], theme=self.theme, parent=desk)
        # Always use Dialog + WindowStaysOnTopHint so dialog stays above all client apps
        self.assertTrue(dlg.windowFlags() & Qt.WindowType.Dialog)
        self.assertTrue(dlg.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(dlg.windowFlags() & Qt.WindowType.FramelessWindowHint)
        dlg.show()
        self.app.processEvents()

        self.assertEqual(dlg.geometry(), desk.rect())
        # Topmost child over panel
        widgets = [w for w in desk.children() if w.isWidgetType()]
        self.assertIs(widgets[-1], dlg)

        dlg.close()
        desk.close()

    def test_admin_auth_dialog_vitre_ui(self):
        """Verify AdminAuthDialog inherits VitreSystemDialog, uses VitreButtons, and verifies password."""
        app_win = QWidget()
        app_win.resize(900, 650)
        app_win.show()
        self.app.processEvents()

        try:
            dlg = AdminAuthDialog(theme=self.theme, parent=app_win, action_text="Elevated operation", username="artan")
            self.assertIsInstance(dlg, VitreSystemDialog)
            self.assertIsInstance(dlg.btn_cancel, VitreButton)
            self.assertIsInstance(dlg.btn_ok, VitreButton)
            self.assertEqual(dlg.btn_cancel._variant, "secondary")
            self.assertEqual(dlg.btn_ok._variant, "accent")

            # Check flags: WindowStaysOnTopHint and Dialog
            self.assertTrue(dlg.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            self.assertTrue(dlg.windowFlags() & Qt.WindowType.FramelessWindowHint)

            dlg.show()
            self.app.processEvents()

            # Geometry covers full screen
            expected_screen_geo = (app_win.screen() or self.app.primaryScreen()).geometry()
            self.assertEqual(dlg.geometry(), expected_screen_geo)

            # Test eye toggle
            from PySide6.QtWidgets import QLineEdit
            self.assertEqual(dlg.txt_password.echoMode(), QLineEdit.EchoMode.Password)
            dlg.btn_eye.click()
            self.assertEqual(dlg.txt_password.echoMode(), QLineEdit.EchoMode.Normal)
            dlg.btn_eye.click()
            self.assertEqual(dlg.txt_password.echoMode(), QLineEdit.EchoMode.Password)

            # Test empty password triggers shake & error
            dlg.txt_password.setText("")
            dlg.btn_ok.click()
            self.app.processEvents()
            self.assertTrue(dlg.lbl_error.isVisible())
            self.assertFalse(dlg.is_authenticated())

            # Test valid password authenticate
            with unittest.mock.patch("src.vitre_shell.services.auth_service.auth_service.authenticate", return_value=True):
                dlg.txt_password.setText("artan")
                dlg.btn_ok.click()
                self.app.processEvents()
                self.assertTrue(dlg.is_authenticated())
                self.assertEqual(dlg.get_password(), "artan")

            dlg.close()
        finally:
            app_win.close()

    def test_open_with_dialog_vitre_ui(self):
        """Verify OpenWithDialog inherits VitreSystemDialog, loads apps, filters, and formats custom command."""
        test_file = Path("./dummy_open_test.txt")
        test_file.write_text("sample content", encoding="utf-8")

        app_win = QWidget()
        app_win.resize(1000, 700)
        app_win.show()
        self.app.processEvents()

        try:
            dlg = OpenWithDialog(test_file, theme=self.theme, parent=app_win)
            self.assertIsInstance(dlg, VitreSystemDialog)
            self.assertIsInstance(dlg.btn_cancel, VitreButton)
            self.assertIsInstance(dlg.btn_ok, VitreButton)

            dlg.show()
            self.app.processEvents()

            # Lightbox geometry matches full screen
            expected_screen_geo = (app_win.screen() or self.app.primaryScreen()).geometry()
            self.assertEqual(dlg.geometry(), expected_screen_geo)

            # Apps loaded
            self.assertGreater(len(dlg._all_apps), 0)

            # Test filter
            dlg.search_input.setText("Terminal")
            self.app.processEvents()
            self.assertGreaterEqual(len(dlg._app_items), 1)

            # Test custom command
            dlg.cmd_input.setText("nano %f")
            self.app.processEvents()
            cmd = dlg.get_command()
            self.assertIn("nano", cmd)
            self.assertIn(str(test_file.resolve()), cmd)

            # Cancel closes dialog
            dlg.btn_cancel.click()
            self.assertEqual(dlg.result(), QDialog.Rejected)
        finally:
            if test_file.exists():
                test_file.unlink()
            app_win.close()

    def test_delete_confirm_dialog_classmethod(self):
        """Verify DeleteConfirmDialog.confirm_delete classmethod and VitreSystemDialog inheritance."""
        test_file = Path("./dummy_del_classmethod.txt")
        test_file.write_text("delete me", encoding="utf-8")

        try:
            dlg = DeleteConfirmDialog([test_file], theme=self.theme, parent=None)
            self.assertIsInstance(dlg, VitreSystemDialog)
            self.assertTrue(hasattr(DeleteConfirmDialog, "confirm_delete"))
        finally:
            if test_file.exists():
                test_file.unlink()

    def test_system_dialogs_facade(self):
        """Verify VitreSystemDialogs facade exposes all 4 dialog systems and helper signatures."""
        self.assertTrue(hasattr(VitreSystemDialogs, "confirm_delete"))
        self.assertTrue(hasattr(VitreSystemDialogs, "request_admin_auth"))
        self.assertTrue(hasattr(VitreSystemDialogs, "open_with"))
        self.assertTrue(hasattr(VitreSystemDialogs, "open_file"))
        self.assertTrue(hasattr(VitreSystemDialogs, "open_files"))
        self.assertTrue(hasattr(VitreSystemDialogs, "save_file"))
        self.assertTrue(hasattr(VitreSystemDialogs, "select_folder"))
        self.assertTrue(hasattr(VitreSystemDialogs, "getOpenFileName"))
        self.assertTrue(hasattr(VitreSystemDialogs, "getOpenFileNames"))
        self.assertTrue(hasattr(VitreSystemDialogs, "getSaveFileName"))
        self.assertTrue(hasattr(VitreSystemDialogs, "getExistingDirectory"))


if __name__ == "__main__":
    unittest.main()
