# -*- coding: utf-8 -*-
"""
Tests for Vitre Driver Manager (vitre_drivers) localization and translation parity.
Verifies that all widgets, sidebar items, categories, and action messages correctly
translate between Turkish (tr) and English (en).
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

from src.vitre_locales import _, set_language, get_default_manager
from src.vitre_locales.catalogs import CATALOG
from src.vitre_drivers.widgets.sidebar import DriversSidebar
from src.vitre_drivers.widgets.overview_view import OverviewView
from src.vitre_drivers.widgets.driver_detail_view import (
    DriverDetailView, _CATEGORY_TITLES, STATUS_META, _CATEGORY_SAMPLE_SETTINGS, _category_title, _status_text
)
from src.vitre_drivers.widgets.updater_view import UpdaterView
from src.vitre_drivers.widgets.gpu_detail_view import GpuDetailView
from src.vitre_drivers.widgets.gpu_settings_window import GpuSettingsContent
from src.vitre_drivers.backend.gpu_info import GpuVendor
from src.vitre_drivers.backend.driver_detector import DriverEntry
from src.vitre_drivers.backend.operations import DriverOperations


class TestDriversI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self):
        set_language("tr")

    def test_english_keys_no_turkish_keys_in_catalog(self):
        """Verify that language catalogs do not have Turkish keys."""
        en_catalog = CATALOG["en"]
        self.assertNotIn("Ekran Kaydedici", en_catalog)
        self.assertNotIn("Gecikme:", en_catalog)
        self.assertNotIn("Hafif", en_catalog)
        self.assertNotIn("Yeni Cihaz Ara", en_catalog)

        # Standard English keys must exist
        self.assertIn("Screen Recorder", en_catalog)
        self.assertIn("Delay:", en_catalog)
        self.assertIn("Light", en_catalog)
        self.assertIn("Search for Devices", en_catalog)

    def test_legacy_aliases_fallback(self):
        """Verify that legacy Turkish keys still translate cleanly via fallback aliases."""
        set_language("tr")
        self.assertEqual(_("Ekran Kaydedici"), "Ekran Kaydedici")
        self.assertEqual(_("Gecikme:"), "Gecikme:")
        self.assertEqual(_("Hafif"), "Hafif")
        self.assertEqual(_("Yeni Cihaz Ara"), "Yeni Cihaz Ara")

        set_language("en")
        self.assertEqual(_("Ekran Kaydedici"), "Screen Recorder")
        self.assertEqual(_("Gecikme:"), "Delay:")
        self.assertEqual(_("Hafif"), "Light")
        self.assertEqual(_("Yeni Cihaz Ara"), "Search for Devices")

    def test_driver_manager_general_strings(self):
        """Test general driver manager strings in Turkish and English."""
        set_language("tr")
        self.assertEqual(_("Vitre Driver Manager"), "Vitre Sürücü Yöneticisi")
        self.assertEqual(_("G-Sync / FreeSync Compatible"), "G-Sync / FreeSync uyumlu")
        self.assertEqual(_("VA-API Hardware Acceleration"), "VA-API donanım hızlandırma")
        self.assertEqual(_("Ultra Low Latency"), "Ultra Düşük Gecikme")
        self.assertEqual(_("Open nvidia-settings"), "nvidia-settings'i Aç")
        self.assertEqual(
            _("{pkg} will be removed. Do you want to continue?", pkg="nvidia-driver"),
            "nvidia-driver kaldırılacak. Devam edilsin mi?"
        )
        self.assertEqual(
            _("{cnt} updates found.", cnt=2),
            "2 güncelleme bulundu."
        )
        self.assertEqual(
            _("{n} packages will be updated...", n=4),
            "4 paket güncellenecek..."
        )
        self.assertEqual(
            _("{n} updates available", n=5),
            "5 güncelleme mevcut"
        )

        set_language("en")
        self.assertEqual(_("Vitre Driver Manager"), "Vitre Driver Manager")
        self.assertEqual(_("G-Sync / FreeSync Compatible"), "G-Sync / FreeSync Compatible")
        self.assertEqual(_("VA-API Hardware Acceleration"), "VA-API Hardware Acceleration")
        self.assertEqual(_("Ultra Low Latency"), "Ultra Low Latency")
        self.assertEqual(_("Open nvidia-settings"), "Open nvidia-settings")
        self.assertEqual(
            _("{pkg} will be removed. Do you want to continue?", pkg="nvidia-driver"),
            "nvidia-driver will be removed. Do you want to continue?"
        )
        self.assertEqual(
            _("{cnt} updates found.", cnt=2),
            "2 updates found."
        )

    def test_sidebar_translations(self):
        """Verify sidebar items are defined in English and translate correctly."""
        # Check that ITEMS keys are in English
        for tab_id, label_key, _icon in DriversSidebar.ITEMS:
            self.assertIn(label_key, CATALOG["en"], f"Sidebar key '{label_key}' must be in en.CATALOG")

        set_language("tr")
        sidebar = DriversSidebar()
        sidebar.retranslate_ui()
        self.assertEqual(sidebar._text_labels["overview"].text(), "Genel Bakış")
        self.assertEqual(sidebar._text_labels["updater"].text(), "Güncelleyici")
        self.assertEqual(sidebar._text_labels["graphics"].text(), "Grafik Kartları")
        self.assertEqual(sidebar._text_labels["network"].text(), "Ağ Aygıtları")
        self.assertEqual(sidebar._text_labels["processor"].text(), "İşlemci")

        set_language("en")
        sidebar.retranslate_ui()
        self.assertEqual(sidebar._text_labels["overview"].text(), "Overview")
        self.assertEqual(sidebar._text_labels["updater"].text(), "Updater")
        self.assertEqual(sidebar._text_labels["graphics"].text(), "Graphics Cards")
        self.assertEqual(sidebar._text_labels["network"].text(), "Network Devices")
        self.assertEqual(sidebar._text_labels["processor"].text(), "Processor")

    def test_driver_detail_view_categories_and_status(self):
        """Verify categories, statuses, and sample settings in DriverDetailView."""
        for cat, title_key in _CATEGORY_TITLES.items():
            self.assertIn(title_key, CATALOG["en"], f"Category key '{title_key}' must be in en.CATALOG")

        set_language("tr")
        self.assertEqual(_category_title("graphics"), "Grafik Kartları")
        self.assertEqual(_category_title("network"), "Ağ Aygıtları")
        self.assertEqual(_category_title("processor"), "İşlemci")
        self.assertEqual(_status_text("active"), "Aktif")
        self.assertEqual(_status_text("update_available"), "Güncelleme Var")
        self.assertEqual(_status_text("missing"), "Eksik")

        set_language("en")
        self.assertEqual(_category_title("graphics"), "Graphics Cards")
        self.assertEqual(_category_title("network"), "Network Devices")
        self.assertEqual(_category_title("processor"), "Processor")
        self.assertEqual(_status_text("active"), "Active")
        self.assertEqual(_status_text("update_available"), "Update Available")
        self.assertEqual(_status_text("missing"), "Missing")

    def test_gpu_detail_view_checkboxes(self):
        """Verify GPU detail view vendor checkboxes retranslate."""
        view = GpuDetailView()

        set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.chk_gflex.text(), "G-Sync / FreeSync uyumlu")
        self.assertEqual(view.chk_vaapi.text(), "VA-API donanım hızlandırma")

        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.chk_gflex.text(), "G-Sync / FreeSync Compatible")
        self.assertEqual(view.chk_vaapi.text(), "VA-API Hardware Acceleration")

    def test_dry_run_and_operations_messages(self):
        """Verify simulation and dry run messages."""
        set_language("tr")
        msg = DriverOperations.dry_run_message("nvidia-driver", "install")
        self.assertIn("[Simülasyon]", msg)
        self.assertIn("pkexec", msg)

        set_language("en")
        msg = DriverOperations.dry_run_message("nvidia-driver", "install")
        self.assertIn("[Simulation]", msg)
        self.assertIn("pkexec", msg)


if __name__ == "__main__":
    unittest.main()
