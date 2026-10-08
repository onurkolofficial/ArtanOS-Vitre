#!/usr/bin/env python3
"""
Unit tests for Settings Welcome Card (HomeView) and Bluetooth Screen (BluetoothView) i18n.
Verifies translations, dynamic language switching, and UI integrity across supported languages.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.home_view import HomeView
from src.vitre_settings.views.bluetooth_view import BluetoothView
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config


class TestBluetoothAndHomeI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def tearDown(self):
        # Always restore to Turkish after tests
        set_language("tr")

    def test_all_keys_present_in_all_30_languages(self):
        """Verify that all 30 languages have translations for home and bluetooth keys."""
        required_keys = [
            "Artan Linux Control Center",
            "System settings, customization and device management center",
            "Wireless device pairing, Bluetooth adapter and peripherals",
            "Bluetooth Status",
            "On • Discoverable by other devices",
            "Off",
            "Paired Devices",
            "Searching for devices…",
            "Search for Devices",
            "No paired or saved Bluetooth devices found.",
            "Unknown Device",
            "Active Connection",
            "Pair",
            "Paired",
            "Discovered Nearby Devices",
            "Scanning for nearby devices…",
            "Bluetooth Properties & Protocol",
            "Adapter MAC:",
            "Device Name:",
            "Version:",
            "Protocol:",
        ]

        for lang in CATALOG.keys():
            set_language(lang)
            for key in required_keys:
                self.assertIn(
                    key,
                    CATALOG[lang],
                    f"Language '{lang}' missing translation for key '{key}'",
                )
                trans = _(key)
                self.assertTrue(
                    bool(trans),
                    f"Translation for '{key}' in '{lang}' returned empty string",
                )

    def test_home_view_retranslate(self):
        """Test that HomeView welcome banner updates upon language change."""
        view = HomeView(theme=self.theme)

        # 1. Turkish (tr)
        set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Artan Linux Kontrol Merkezi")
        self.assertEqual(
            view.sub_lbl.text(),
            "Sistem ayarları, kişiselleştirme ve cihaz yönetim merkezi",
        )
        self.assertEqual(view.sec_title.text(), "Ayarlar")

        # 2. English (en)
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Artan Linux Control Center")
        self.assertEqual(
            view.sub_lbl.text(),
            "System settings, customization and device management center",
        )
        self.assertEqual(view.sec_title.text(), "Settings")

        # 3. German (de)
        set_language("de")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Artan Linux Kontrollzentrum")
        self.assertEqual(
            view.sub_lbl.text(),
            "Systemeinstellungen, Personalisierung und Geräteverwaltungszentrum",
        )

        # 4. French (fr)
        set_language("fr")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Centre de contrôle Artan Linux")

        # 5. Russian (ru)
        set_language("ru")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Центр управления Artan Linux")

    def test_bluetooth_view_retranslate(self):
        """Test that BluetoothView updates all labels upon language change."""
        view = BluetoothView(theme=self.theme)

        # 1. Turkish (tr)
        set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Bluetooth")
        self.assertEqual(
            view.sub_lbl.text(),
            "Kablosuz aygıt eşleştirme, Bluetooth adaptörü ve çevre birimleri",
        )
        self.assertEqual(view.sec_bt.text(), "Bluetooth Durumu")
        self.assertEqual(view.lbl_paired.text(), "Eşleşmiş Cihazlar")
        self.assertEqual(view.btn_scan.text().strip(), "Yeni Cihaz Ara")
        self.assertIn(view.sec_props.text(), ["Bluetooth Özellikleri & Protokol", "Bluetooth Özellikleri ve Protokol"])

        # 2. English (en)
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Bluetooth")
        self.assertEqual(
            view.sub_lbl.text(),
            "Wireless device pairing, Bluetooth adapter and peripherals",
        )
        self.assertEqual(view.sec_bt.text(), "Bluetooth Status")
        self.assertEqual(view.lbl_paired.text(), "Paired Devices")
        self.assertEqual(view.btn_scan.text().strip(), "Search for Devices")
        self.assertEqual(view.sec_props.text(), "Bluetooth Properties & Protocol")

        # 3. German (de)
        set_language("de")
        view.retranslate_ui()
        self.assertEqual(view.sec_bt.text(), "Bluetooth-Status")
        self.assertEqual(view.lbl_paired.text(), "Gekoppelte Geräte")
        self.assertEqual(view.btn_scan.text().strip(), "Nach Geräten suchen")
        self.assertEqual(view.sec_props.text(), "Bluetooth-Eigenschaften & Protokoll")

        # 4. Spanish (es)
        set_language("es")
        view.retranslate_ui()
        self.assertEqual(view.sec_bt.text(), "Estado de Bluetooth")
        self.assertEqual(view.lbl_paired.text(), "Dispositivos emparejados")
        self.assertEqual(view.btn_scan.text().strip(), "Buscar dispositivos")

    def test_bluetooth_action_item_decoupled(self):
        """Test device item creation with decoupled action_type."""
        view = BluetoothView(theme=self.theme)
        set_language("en")

        # Active connected device -> Disconnect
        item_active = view._create_bt_device_item(
            "bluetooth", "Sony WH-1000XM5", "MAC: AA:BB:CC", "Disconnect",
            "Connected", is_active=True, mac="AA:BB:CC", action_type="disconnect"
        )
        btn = item_active.findChild(type(view.btn_scan))
        self.assertIsNotNone(btn)
        self.assertEqual(btn.text(), "Disconnect")

        # Paired disconnected device -> Connect
        item_paired = view._create_bt_device_item(
            "bluetooth", "Logitech MX Master 3S", "MAC: 11:22:33", "Connect",
            "Paired", is_active=False, mac="11:22:33", action_type="connect"
        )
        btn_connect = item_paired.findChild(type(view.btn_scan))
        self.assertIsNotNone(btn_connect)
        self.assertEqual(btn_connect.text(), "Connect")


if __name__ == "__main__":
    unittest.main()
