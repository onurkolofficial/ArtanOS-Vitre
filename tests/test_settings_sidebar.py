"""
Unit test suite for Vitre Settings sidebar categories, order, and Ana Sayfa translation.
"""

import os
import sys
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
import src.vitre_locales as vl
from src.vitre_settings.window import SettingsContentWidget
from src.vitre_shell.theme import Theme


class TestSettingsSidebar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        vl.set_language("tr")

    def test_sidebar_categories_and_order_tr(self):
        widget = SettingsContentWidget(start_tab="home")
        widget.resize(1000, 700)
        widget.show()

        # 1. Verify Home button says "Ana Sayfa" and NOT "Ev" or "Ev Dizini"
        home_btn = widget._nav_buttons.get("home")
        self.assertIsNotNone(home_btn)
        self.assertIn("Ana Sayfa", home_btn.text())
        self.assertNotIn("Ev Dizini", home_btn.text())

        # 2. Verify all category headers exist with Turkish titles
        cat_labels = {cid: lbl.text() for cid, (lbl, msgid) in widget._category_labels.items()}
        self.assertEqual(cat_labels.get("connections"), "Bağlantılar")
        self.assertEqual(cat_labels.get("devices"), "Cihazlar")
        self.assertEqual(cat_labels.get("personalization"), "Kişiselleştirme")
        self.assertEqual(cat_labels.get("applications"), "Uygulamalar")
        self.assertEqual(cat_labels.get("account"), "Hesap")
        self.assertEqual(cat_labels.get("localization"), "Yerelleştirme")

        # 3. Verify exact menu order of all 20 tabs
        expected_order = [
            "home",
            "network",
            "bluetooth",
            "display",
            "sound",
            "mouse",
            "power",
            "storage",
            "appearance",
            "desktop",
            "panels",
            "icons",
            "apps",
            "app_notifications",
            "app_permissions",
            "shortcuts",
            "users",
            "language",
            "datetime",
            "about",
        ]
        actual_order = [tid for tid, _icon, _msg in widget._nav_items_data]
        self.assertEqual(actual_order, expected_order)

        # 4. Verify _TAB_INDEX maps 1-to-1 to 0..19
        for idx, tid in enumerate(expected_order):
            self.assertEqual(widget._TAB_INDEX[tid], idx)

        # 5. Verify tab selection works for each tab
        for tid in ("network", "display", "storage", "appearance", "apps", "app_notifications", "app_permissions", "users", "language", "about"):
            widget._select_tab(tid)
            self.assertEqual(widget.current_tab, tid)
            self.assertEqual(widget.stack.currentIndex(), widget._TAB_INDEX[tid])

    def test_sidebar_retranslation_to_english(self):
        widget = SettingsContentWidget(start_tab="home")
        widget.resize(1000, 700)
        widget.show()

        # Switch to English
        vl.set_language("en")
        widget.retranslate_ui()

        home_btn = widget._nav_buttons.get("home")
        self.assertIn("Home", home_btn.text())

        cat_labels = {cid: lbl.text() for cid, (lbl, msgid) in widget._category_labels.items()}
        self.assertEqual(cat_labels.get("connections"), "Connections")
        self.assertEqual(cat_labels.get("devices"), "Devices")
        self.assertEqual(cat_labels.get("personalization"), "Personalization")
        self.assertEqual(cat_labels.get("applications"), "Applications")
        self.assertEqual(cat_labels.get("account"), "Account")
        self.assertEqual(cat_labels.get("localization"), "Localization")

        # Switch back to Turkish
        vl.set_language("tr")
        widget.retranslate_ui()
        self.assertIn("Ana Sayfa", widget._nav_buttons["home"].text())
        self.assertEqual(widget._category_labels["connections"][0].text(), "Bağlantılar")


if __name__ == "__main__":
    unittest.main()
