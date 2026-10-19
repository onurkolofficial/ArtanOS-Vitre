# -*- coding: utf-8 -*-
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QDialog
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent

from src.vitre_ui.dialogs import DeleteConfirmDialog, ProtectedFolderDialog, VitreDialog
from src.vitre_ui.controls.button import VitreButton
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem


class TestDeleteConfirmDialogVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_delete_confirm_dialog_vitre_ui_components(self):
        """Verify DeleteConfirmDialog inherits from VitreDialog and uses VitreButtons."""
        theme = Theme(config)
        test_file = Path("./test_dummy_file.txt")
        test_file.write_text("dummy content", encoding="utf-8")
        try:
            dlg = DeleteConfirmDialog([test_file], theme=theme, parent=None, is_desktop=True)
            self.assertIsInstance(dlg, VitreDialog)
            self.assertIsInstance(dlg.btn_cancel, VitreButton)
            self.assertIsInstance(dlg.btn_delete, VitreButton)
            self.assertEqual(dlg.btn_delete._variant, "danger")
            self.assertEqual(dlg.btn_cancel._variant, "secondary")

            # Verify title and badge
            self.assertTrue(dlg.lbl_title.text())
            self.assertTrue(dlg.lbl_desc.text())
            self.assertEqual(dlg.icon_name, "trash")

            # Verify button click signals
            dlg.show()
            self.app.processEvents()

            # Test accept
            dlg.btn_delete.click()
            self.assertEqual(dlg.result(), QDialog.Accepted)
        finally:
            if test_file.exists():
                test_file.unlink()

    def test_delete_confirm_dialog_with_desktop_parent_is_interactive(self):
        """Verify dialog opened with desktop parent (WindowStaysOnBottomHint) does not freeze or block clicks."""
        theme = Theme(config)
        desk = QWidget()
        desk.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
        desk.setAttribute(Qt.WidgetAttribute.WA_X11NetWmWindowTypeDesktop, True)
        desk.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        desk.resize(1920, 1080)
        desk.show()

        test_file = Path("./test_desktop_del.txt")
        test_file.write_text("sample", encoding="utf-8")
        try:
            dlg = DeleteConfirmDialog([test_file], theme=theme, parent=desk, is_desktop=True)
            dlg.show()
            self.app.processEvents()

            # Ensure dialog is top-level or embedded SubWindow and not trapped underneath desktop
            self.assertTrue(dlg.windowFlags() & (Qt.WindowType.Dialog | Qt.WindowType.SubWindow))
            self.assertFalse(dlg.windowFlags() & Qt.WindowType.WindowStaysOnBottomHint)

            # Test clicking cancel button
            dlg.btn_cancel.click()
            self.assertEqual(dlg.result(), QDialog.Rejected)
        finally:
            if test_file.exists():
                test_file.unlink()
            desk.close()

    def test_protected_folder_dialog_vitre_ui(self):
        """Verify ProtectedFolderDialog inherits from VitreDialog and has VitreButton."""
        theme = Theme(config)
        dummy_dir = Path.home() / "Desktop"
        dlg = ProtectedFolderDialog([dummy_dir], theme=theme, parent=None)
        self.assertIsInstance(dlg, VitreDialog)
        self.assertIsInstance(dlg.btn_ok, VitreButton)
        self.assertEqual(dlg.btn_ok._variant, "primary")

        dlg.show()
        self.app.processEvents()
        dlg.btn_ok.click()
        self.assertEqual(dlg.result(), QDialog.Accepted)

    def test_delete_confirm_dialog_mouse_interaction(self):
        """Verify clicking inside card does not hide dialog, and clicking backdrop rejects."""
        theme = Theme(config)
        test_file = Path("./test_mouse_interaction.txt")
        test_file.write_text("hello", encoding="utf-8")
        try:
            dlg = DeleteConfirmDialog([test_file], theme=theme, parent=None)
            dlg.show()
            dlg.main_layout.activate()
            self.app.processEvents()

            # 1. Click inside card: dialog must remain open and visible
            card_center = dlg.card.geometry().center()
            press_inside = QMouseEvent(QEvent.Type.MouseButtonPress, card_center.toPointF() if hasattr(card_center, "toPointF") else card_center, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            dlg.mousePressEvent(press_inside)
            self.app.processEvents()
            self.assertTrue(dlg.isVisible())

            # 2. Click outside card on the blurred backdrop: dialog must reject and close
            backdrop_point = QPoint(10, 10)
            self.assertFalse(dlg.card.geometry().contains(backdrop_point))
            press_outside = QMouseEvent(QEvent.Type.MouseButtonPress, backdrop_point, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            dlg.mousePressEvent(press_outside)
            self.app.processEvents()
            self.assertEqual(dlg.result(), QDialog.Rejected)
        finally:
            if test_file.exists():
                test_file.unlink()


if __name__ == "__main__":
    unittest.main()
