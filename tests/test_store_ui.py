# -*- coding: utf-8 -*-
"""
Tests for Vitre Store toolbar button styling and localization completeness.
"""

import os
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import QSize

import src.vitre_locales as vl
from src.vitre_locales import _
from src.vitre_shell.window_manager.container import VitreWindowContainer
from src.vitre_store.window import create_store_widget, StoreContentWidget
from src.vitre_store.toolbar import StoreToolbar
from src.vitre_store.sidebar import StoreSidebar
from src.vitre_store.models import StoreCategory, StoreCatalog


class TestStoreUIAndLocalization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_store_toolbar_buttons_styling(self):
        """Verifies that back, forward, and refresh buttons have frosted-glass styling and not empty/black."""
        toolbar = StoreToolbar()
        self.assertIn("rgba", toolbar.btn_back.styleSheet())
        self.assertIn("border-radius", toolbar.btn_back.styleSheet())
        self.assertIn("rgba", toolbar.btn_forward.styleSheet())
        self.assertIn("rgba", toolbar.btn_refresh.styleSheet())

    def test_container_titlebar_store_header_styling(self):
        """Verifies that when store is attached to VitreTitleBar, buttons receive titlebar frosted glass style."""
        dummy_parent = QWidget()
        container = VitreWindowContainer("vitre-store", "Vitre Store", "store", dummy_parent)
        content = create_store_widget()
        container.set_content_widget(content)

        # Refresh button in titlebar
        refresh_btn = container.titlebar.store_refresh_btn
        self.assertIsNotNone(refresh_btn)
        self.assertIn("background:", refresh_btn.styleSheet())
        self.assertIn("border:", refresh_btn.styleSheet())
        self.assertIn("border-radius: 6px", refresh_btn.styleSheet())

        # Nav buttons in titlebar
        nav_btns = container.titlebar.store_nav_widget.findChildren(QPushButton)
        self.assertEqual(len(nav_btns), 2)
        for btn in nav_btns:
            self.assertIn("background:", btn.styleSheet())
            self.assertIn("border:", btn.styleSheet())
            self.assertIn("border-radius: 6px", btn.styleSheet())

        # Title widget in titlebar
        title_lbl = container.titlebar.store_title_widget
        self.assertIsNotNone(title_lbl)
        self.assertIn("font-weight: 700", title_lbl.styleSheet())

    def test_sidebar_translations_and_dynamic_switch(self):
        """Tests that sidebar categories and search bar update dynamically across languages."""
        content = create_store_widget()

        # Test Turkish
        vl.set_language("tr")
        self.assertEqual(content.sidebar.lbl_categories.text(), "KATEGORILER")
        self.assertEqual(content.sidebar.lbl_manage.text(), "YÖNET")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.DISCOVER].text(), "Keşfet")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.DEVELOPMENT].text(), "Geliştirme")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.GRAPHICS].text(), "Grafik ve Tasarım")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.PRODUCTIVITY].text(), "Üretkenlik")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.INSTALLED].text(), "Yüklü Uygulamalar")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.UPDATES].text(), "Güncellemeler")
        self.assertEqual(content.view_discover.search_header.search_input.placeholderText(), "Uygulama, oyun, araç ara...")

        # Test English
        vl.set_language("en")
        self.assertEqual(content.sidebar.lbl_categories.text(), "CATEGORIES")
        self.assertEqual(content.sidebar.lbl_manage.text(), "MANAGE")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.DISCOVER].text(), "Discover")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.DEVELOPMENT].text(), "Development")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.GRAPHICS].text(), "Graphics & Design")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.PRODUCTIVITY].text(), "Productivity")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.INSTALLED].text(), "Installed Apps")
        self.assertEqual(content.sidebar._text_labels[StoreCategory.UPDATES].text(), "Updates")
        self.assertEqual(content.view_discover.search_header.search_input.placeholderText(), "Search apps, games, tools...")

        # Revert to tr
        vl.set_language("tr")

    def test_all_30_languages_have_store_keys(self):
        """Ensures that all 30 language catalogs have the store keys present and non-empty."""
        from src.vitre_locales.languages.en import CATALOG as en
        store_keys = [
            'Discover', 'Categories', 'Graphics & Design', 'Productivity',
            'Internet & Network', 'Audio & Video', 'Utilities & System',
            'Manage', 'Installed Apps', 'Updates', 'Search apps, games, tools...',
            'Search in', 'Search', 'Refresh Catalog', 'Trending Applications',
            "Editor's Choice", 'FEATURED APPLICATION', 'Install', 'Update', 'Update All'
        ]
        for lang_code in vl.available_languages():
            mod = __import__(f"src.vitre_locales.languages.{lang_code}", fromlist=["CATALOG"])
            catalog = getattr(mod, "CATALOG")
            for k in store_keys:
                self.assertIn(k, catalog, f"Key '{k}' missing in {lang_code}.py")
                self.assertTrue(len(catalog[k]) > 0, f"Key '{k}' is empty in {lang_code}.py")


if __name__ == "__main__":
    unittest.main()
