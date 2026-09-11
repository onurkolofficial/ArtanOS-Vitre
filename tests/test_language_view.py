"""
Unit and integration tests for LanguageView (Vitre Settings Language & Keyboard).
Validates crash-free in-place retranslation, regional format updates, and RTL handling.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QTimer

from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import get_current_language, set_language
from src.vitre_settings.views.language_view import LanguageView, REGIONAL_FORMATS


app = QApplication.instance() or QApplication(sys.argv)


class TestLanguageView(unittest.TestCase):
    def setUp(self):
        set_language("tr")
        self.view = LanguageView()

    def tearDown(self):
        set_language("tr")

    def test_initial_state(self):
        self.assertEqual(get_current_language(), "tr")
        self.assertEqual(self.view.regional_format, "tr_TR")
        self.assertEqual(self.view.active_kb_id, "tr-q")
        self.assertIsNotNone(self.view.layout())

    def test_switch_language_in_place(self):
        initial_layout = self.view.layout()
        
        # Switch to English
        self.view._do_switch_language("en")
        app.processEvents()

        self.assertEqual(get_current_language(), "en")
        self.assertEqual(self.view.regional_format, "en_US")
        self.assertEqual(self.view.active_kb_id, "en-us")
        # Ensure layout was NOT destroyed and recreated
        self.assertIs(self.view.layout(), initial_layout)
        self.assertEqual(self.view.title_lbl.text(), "Language & Input")

    def test_switch_to_rtl_language(self):
        initial_layout = self.view.layout()

        # Switch to Arabic
        self.view._do_switch_language("ar")
        app.processEvents()

        self.assertEqual(get_current_language(), "ar")
        self.assertEqual(self.view.regional_format, "ar_SA")
        self.assertEqual(self.view.active_kb_id, "ar")
        self.assertIs(self.view.layout(), initial_layout)
        self.assertEqual(app.layoutDirection(), Qt.LayoutDirection.RightToLeft)

        # Switch back to Turkish (LTR)
        self.view._do_switch_language("tr")
        app.processEvents()
        self.assertEqual(get_current_language(), "tr")
        self.assertEqual(app.layoutDirection(), Qt.LayoutDirection.LeftToRight)

    def test_regional_format_update_without_layout_change(self):
        initial_layout = self.view.layout()

        # Find index for de_DE
        combo_reg = self.view.combo_reg
        de_idx = -1
        for i in range(combo_reg.count()):
            if combo_reg.itemData(i) == "de_DE":
                de_idx = i
                break
        self.assertGreater(de_idx, -1)

        self.view._on_reg_combo_activated(de_idx)
        self.assertEqual(self.view.regional_format, "de_DE")
        self.assertIs(self.view.layout(), initial_layout)
        self.assertIn("€", self.view.lbl_fmt_curr_val.text())

    def test_keyboard_layout_update(self):
        initial_layout = self.view.layout()

        # Switch to French layout
        combo_kb = self.view.combo_kb
        fr_idx = -1
        for i in range(combo_kb.count()):
            if combo_kb.itemData(i) == "fr":
                fr_idx = i
                break
        self.assertGreater(fr_idx, -1)

        self.view._on_kb_combo_activated(fr_idx)
        self.assertEqual(self.view.active_kb_id, "fr")
        self.assertIs(self.view.layout(), initial_layout)
        self.assertEqual(self.view.vkb.layout_id, "fr")

    def test_update_theme_preserves_layout(self):
        initial_layout = self.view.layout()
        self.view.update_theme()
        self.assertIs(self.view.layout(), initial_layout)


if __name__ == "__main__":
    unittest.main()
