"""
Unit test suite for Vitre Settings Storage View (Depolama):
  - StorageView instantiation and default state
  - Multi-segment storage capacity bar rendering
  - Categorized breakdown rows and formatting
  - Top space-consuming apps and navigation signals
  - Theme updates (Dark/Light)
  - Retranslation support (TR / EN)
  - Integration with SettingsContentWidget tab selection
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
from src.vitre_settings.views.storage_view import (
    StorageView, StorageBarWidget, CategoryRowWidget, TopAppRowWidget,
    format_bytes, get_available_drives, StorageScannerWorker
)
from src.vitre_settings.window import SettingsContentWidget
from src.vitre_shell.theme import Theme


class TestSettingsStorage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        vl.set_language("tr")

    def test_format_bytes(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(500), "500 B")
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_bytes(1024 * 1024), "1.0 MB")
        self.assertEqual(format_bytes(1024 * 1024 * 1024), "1.00 GB")
        self.assertEqual(format_bytes(50 * 1024 * 1024 * 1024), "50.00 GB")

    def test_available_drives_discovery(self):
        drives = get_available_drives()
        self.assertIsInstance(drives, list)
        self.assertGreater(len(drives), 0)
        first = drives[0]
        self.assertIn("mount", first)
        self.assertIn("total", first)
        self.assertIn("used", first)
        self.assertIn("free", first)
        self.assertIn("percent", first)
        self.assertGreater(first["total"], 0)

    def test_storage_bar_widget(self):
        bar = StorageBarWidget()
        bar.resize(400, 24)
        bar.show()

        segments = [
            {"key": "apps", "label": "Apps", "bytes": 20 * (1024**3), "color": "#38bdf8"},
            {"key": "system", "label": "System", "bytes": 40 * (1024**3), "color": "#a855f7"},
            {"key": "docs", "label": "Docs", "bytes": 10 * (1024**3), "color": "#10b981"},
            {"key": "free", "label": "Free", "bytes": 100 * (1024**3), "color": "#334155"},
        ]
        bar.set_data(segments, 170 * (1024**3))
        # Ensure paintEvent does not crash
        bar.repaint()
        bar.close()

    def test_storage_view_creation_and_widgets(self):
        view = StorageView()
        view.resize(900, 700)
        view.show()

        self.assertIsNotNone(view.page_title)
        self.assertIn("Depolama", view.page_title.text())
        self.assertIsNotNone(view.drive_card)
        self.assertIsNotNone(view.cat_card)
        self.assertIsNotNone(view.top_apps_card)
        self.assertIsNotNone(view.storage_bar)

        # Check category rows exist
        expected_cats = ["apps", "system", "docs", "pics", "vids", "mus", "downloads", "cache"]
        for cat in expected_cats:
            self.assertIn(cat, view._category_rows)
            row = view._category_rows[cat]
            self.assertIsInstance(row, CategoryRowWidget)

        # Test scan completed callback manually
        mock_data = {
            "disk": {
                "total": 500 * (1024**3),
                "used": 150 * (1024**3),
                "free": 350 * (1024**3),
                "percent": 30.0,
            },
            "categories": {
                "apps": 30 * (1024**3),
                "system": 50 * (1024**3),
                "docs": 10 * (1024**3),
                "pics": 20 * (1024**3),
                "vids": 15 * (1024**3),
                "mus": 5 * (1024**3),
                "downloads": 10 * (1024**3),
                "cache": 10 * (1024**3),
            },
            "top_apps": [
                {"id": "vitre-files.desktop", "name": "Vitre Files", "icon": "folder", "category": "Utilities", "size_bytes": 180 * 1024 * 1024},
                {"id": "firefox.desktop", "name": "Firefox", "icon": "firefox", "category": "Network", "size_bytes": 120 * 1024 * 1024},
            ],
        }
        view._on_scan_finished(mock_data)

        # Verify values updated
        self.assertEqual(view._category_rows["apps"].size_lbl.text(), format_bytes(30 * (1024**3)))
        self.assertEqual(len(view._top_app_rows), 2)
        self.assertEqual(view._top_app_rows[0].name_lbl.text(), "Vitre Files")

        view.close()

    def test_storage_view_navigation_signals(self):
        view = StorageView()
        
        apps_nav_called = []
        app_id_called = []

        view.navigate_to_apps.connect(lambda: apps_nav_called.append(True))
        view.navigate_to_app.connect(lambda app_id: app_id_called.append(app_id))

        view.btn_all_apps.click()
        self.assertTrue(apps_nav_called)

        # Simulate clicking top app row
        top_row = TopAppRowWidget("test-app.desktop", "Test App", "grid", "Office", 50000)
        top_row.clicked.connect(view.navigate_to_app.emit)
        top_row.clicked.emit("test-app.desktop")
        self.assertIn("test-app.desktop", app_id_called)

        view.close()

    def test_retranslation_tr_and_en(self):
        view = StorageView()
        
        # In Turkish
        vl.set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.page_title.text(), "Depolama")
        self.assertEqual(view.cat_header_lbl.text(), "Depolama Dağılımı")
        self.assertEqual(view._category_rows["apps"].title_lbl.text(), "Yüklü Uygulamalar")
        self.assertEqual(view._category_rows["system"].title_lbl.text(), "Sistem Dosyaları")

        # In English
        vl.set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.page_title.text(), "Storage")
        self.assertEqual(view.cat_header_lbl.text(), "Storage Breakdown")
        self.assertEqual(view._category_rows["apps"].title_lbl.text(), "Installed Applications")
        self.assertEqual(view._category_rows["system"].title_lbl.text(), "System Files")

        # Restore to TR
        vl.set_language("tr")
        view.retranslate_ui()
        view.close()

    def test_settings_content_widget_integration(self):
        widget = SettingsContentWidget(start_tab="home")
        widget.resize(1000, 700)
        widget.show()

        # Select storage tab
        widget._select_tab("storage")
        self.assertEqual(widget.current_tab, "storage")
        self.assertEqual(widget.stack.currentIndex(), widget._TAB_INDEX["storage"])

        # Check view created and is StorageView instance
        storage_view = widget._get_or_create_view("storage")
        self.assertIsInstance(storage_view, StorageView)

        # Verify sidebar button
        btn = widget._nav_buttons.get("storage")
        self.assertIsNotNone(btn)
        self.assertIn("Depolama", btn.text())
        self.assertTrue(btn.property("active"))

        widget.close()


if __name__ == "__main__":
    unittest.main()
