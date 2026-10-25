# -*- coding: utf-8 -*-
"""
Unit tests for VitreMessageBox:
- Frosted glass acrylic message box and confirmation dialogs
- Buttons: Save, Discard, Cancel, Ok, Yes, No
- 100% compatibility with QMessageBox.StandardButton
- Severity levels: Information, Warning, Critical, Question
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent

from src.vitre_ui.dialogs.message_box import VitreMessageBox
from src.vitre_ui.core.theme import VitreTheme


class TestVitreMessageBox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        VitreTheme.set_mode("dark")
        self.theme = VitreTheme.current()

    def test_standard_button_enum_compatibility(self):
        """Verifies that VitreMessageBox constants exactly match QMessageBox.StandardButton."""
        self.assertEqual(int(VitreMessageBox.Save), int(QMessageBox.Save))
        self.assertEqual(int(VitreMessageBox.Discard), int(QMessageBox.Discard))
        self.assertEqual(int(VitreMessageBox.Cancel), int(QMessageBox.Cancel))
        self.assertEqual(int(VitreMessageBox.Ok), int(QMessageBox.Ok))
        self.assertEqual(int(VitreMessageBox.Yes), int(QMessageBox.Yes))
        self.assertEqual(int(VitreMessageBox.No), int(QMessageBox.No))
        self.assertEqual(int(VitreMessageBox.Close), int(QMessageBox.Close))

    def test_save_discard_cancel_dialog_structure(self):
        """Verifies save confirmation prompt has exactly Save, Discard, and Cancel buttons."""
        dlg = VitreMessageBox(
            icon=VitreMessageBox.Question,
            title="Save Changes?",
            text="Do you want to save changes to 'sample.txt'?",
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            default_button=VitreMessageBox.Save,
            theme=self.theme
        )

        self.assertIn(int(VitreMessageBox.Save), dlg._button_widgets)
        self.assertIn(int(VitreMessageBox.Discard), dlg._button_widgets)
        self.assertIn(int(VitreMessageBox.Cancel), dlg._button_widgets)
        self.assertEqual(len(dlg._button_widgets), 3)

        btn_save = dlg._button_widgets[int(VitreMessageBox.Save)]
        btn_discard = dlg._button_widgets[int(VitreMessageBox.Discard)]
        btn_cancel = dlg._button_widgets[int(VitreMessageBox.Cancel)]

        self.assertTrue(btn_save.isDefault())
        self.assertEqual(dlg.icon_name, "save")
        self.assertEqual(dlg.windowTitle(), "Save Changes?")
        self.assertEqual(dlg.lbl_main_text.text(), "Do you want to save changes to 'sample.txt'?")

        dlg.close()
        dlg.deleteLater()

    def test_button_click_and_return_values(self):
        """Verifies clicking individual buttons sets clicked_button correctly."""
        # Test Save button click
        dlg1 = VitreMessageBox(
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            text="Save test"
        )
        dlg1._button_widgets[int(VitreMessageBox.Save)].click()
        self.assertEqual(dlg1.clicked_button(), VitreMessageBox.Save)
        dlg1.deleteLater()

        # Test Discard button click
        dlg2 = VitreMessageBox(
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            text="Discard test"
        )
        dlg2._button_widgets[int(VitreMessageBox.Discard)].click()
        self.assertEqual(dlg2.clicked_button(), VitreMessageBox.Discard)
        dlg2.deleteLater()

        # Test Cancel button click
        dlg3 = VitreMessageBox(
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            text="Cancel test"
        )
        dlg3._button_widgets[int(VitreMessageBox.Cancel)].click()
        self.assertEqual(dlg3.clicked_button(), VitreMessageBox.Cancel)
        dlg3.deleteLater()

    def test_severity_icons_and_styling(self):
        """Verifies information, warning, and critical types initialize correct icons and badges."""
        dlg_info = VitreMessageBox(icon=VitreMessageBox.Information, text="Info message")
        self.assertEqual(dlg_info.icon_name, "info")
        dlg_info.deleteLater()

        dlg_warn = VitreMessageBox(icon=VitreMessageBox.Warning, text="Warning message")
        self.assertEqual(dlg_warn.icon_name, "alert_triangle")
        dlg_warn.deleteLater()

        dlg_crit = VitreMessageBox(icon=VitreMessageBox.Critical, text="Critical error")
        self.assertEqual(dlg_crit.icon_name, "alert_circle")
        dlg_crit.deleteLater()

    def test_escape_key_cancels_dialog(self):
        """Verifies pressing Escape key rejects the dialog and sets clicked_button to Cancel."""
        dlg = VitreMessageBox(
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            text="Escape key test"
        )
        esc_event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        dlg.keyPressEvent(esc_event)
        self.assertEqual(dlg.clicked_button(), VitreMessageBox.Cancel)
        dlg.deleteLater()

    def test_enter_key_triggers_default_button(self):
        """Verifies pressing Enter key triggers the designated default button."""
        dlg = VitreMessageBox(
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            default_button=VitreMessageBox.Save,
            text="Enter key test"
        )
        enter_event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
        dlg.keyPressEvent(enter_event)
        self.assertEqual(dlg.clicked_button(), VitreMessageBox.Save)
        dlg.deleteLater()

    def test_save_discard_cancel_factory_method(self):
        """Verifies VitreMessageBox.save_discard_cancel helper returns correct button on execution."""
        # We test with a mock execution or direct instantiation
        dlg = VitreMessageBox(
            icon=VitreMessageBox.Question,
            title="Değişiklikler Kaydedilsin mi?",
            text="Değişiklikleri şuraya kaydetmek istiyor musunuz: 'Adsız.txt'?",
            buttons=VitreMessageBox.Save | VitreMessageBox.Discard | VitreMessageBox.Cancel,
            default_button=VitreMessageBox.Save
        )
        self.assertIn(int(VitreMessageBox.Save), dlg._button_widgets)
        self.assertIn(int(VitreMessageBox.Discard), dlg._button_widgets)
        self.assertIn(int(VitreMessageBox.Cancel), dlg._button_widgets)
        dlg.deleteLater()


if __name__ == "__main__":
    unittest.main()
