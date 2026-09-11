#!/usr/bin/env python3
"""
Unit tests for Settings "Network & Internet" (Ağ ve İnternet) view internationalization.
Verifies that all sections, cards, toggle descriptions, device properties,
and dynamic retranslation work seamlessly across 30 supported languages.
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
from src.vitre_settings.views.network_view import NetworkView
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config


class TestNetworkI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_network_view_dynamic_retranslate(self):
        """Test that NetworkView dynamically updates all UI components when retranslate_ui is called."""
        view = NetworkView(theme=self.theme)

        # 1. Turkish (tr)
        set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Ağ ve İnternet")
        self.assertEqual(view.sec_wifi.text(), "Kablosuz Ağ (Wi-Fi)")
        self.assertEqual(view.sec_eth.text(), "Kablolu Ağ (Ethernet)")
        self.assertEqual(view.sec_vpn.text(), "Sanal Özel Ağ (VPN)")
        self.assertEqual(view.sec_hotspot.text(), "Mobil Etkin Nokta ve Uçak Modu")
        self.assertEqual(view.sec_adv.text(), "Gelişmiş Ağ ve Donanım Bilgileri")
        self.assertEqual(view.btn_refresh.text().strip(), "Yenile")

        # 2. English (en)
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Network & Internet")
        self.assertEqual(view.sec_wifi.text(), "Wireless Network (Wi-Fi)")
        self.assertEqual(view.sec_eth.text(), "Wired Network (Ethernet)")
        self.assertEqual(view.sec_vpn.text(), "Virtual Private Network (VPN)")
        self.assertEqual(view.sec_hotspot.text(), "Mobile Hotspot and Airplane Mode")
        self.assertEqual(view.sec_adv.text(), "Advanced Network & Hardware Details")
        self.assertEqual(view.btn_refresh.text().strip(), "Refresh")

        # 3. Korean (ko)
        set_language("ko")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "네트워크 및 인터넷")
        self.assertEqual(view.sec_wifi.text(), "무선 네트워크 (Wi-Fi)")
        self.assertEqual(view.sec_eth.text(), "유선 네트워크 (이더넷)")
        self.assertEqual(view.sec_vpn.text(), "가상 사설망 (VPN)")
        self.assertEqual(view.sec_hotspot.text(), "모바일 핫스팟 및 비행기 탑승 모드")
        self.assertEqual(view.sec_adv.text(), "고급 네트워크 및 하드웨어 세부 정보")
        self.assertEqual(view.btn_refresh.text().strip(), "새로 고침")

        # 4. German (de)
        set_language("de")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Netzwerk & Internet")
        self.assertEqual(view.sec_wifi.text(), "Drahtloses Netzwerk (WLAN)")
        self.assertEqual(view.sec_eth.text(), "Kabelgebundenes Netzwerk (Ethernet)")
        self.assertEqual(view.sec_vpn.text(), "Virtuelles Privates Netzwerk (VPN)")
        self.assertEqual(view.sec_hotspot.text(), "Mobiler Hotspot und Flugmodus")
        self.assertEqual(view.sec_adv.text(), "Erweiterte Netzwerk- & Hardwaredetails")
        self.assertEqual(view.btn_refresh.text().strip(), "Aktualisieren")

        # 5. Russian (ru)
        set_language("ru")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Сеть и Интернет")
        self.assertEqual(view.sec_wifi.text(), "Беспроводная сеть (Wi-Fi)")
        self.assertEqual(view.sec_eth.text(), "Проводная сеть (Ethernet)")
        self.assertEqual(view.sec_vpn.text(), "Виртуальная частная сеть (VPN)")
        self.assertEqual(view.sec_hotspot.text(), "Мобильная точка доступа и режим полёта")
        self.assertEqual(view.sec_adv.text(), "Дополнительные сведения о сети и оборудовании")
        self.assertEqual(view.btn_refresh.text().strip(), "Обновить")

        # Reset to Turkish for clean test state
        set_language("tr")

    def test_all_network_keys_in_all_30_languages(self):
        """Verifies that all 30 languages have native translations for all network keys."""
        network_keys = [
            "Wi-Fi networks, Ethernet connections, IP configuration and internet access",
            "Wireless Network (Wi-Fi)",
            "Search for wireless networks and connect automatically",
            "CONNECTED NETWORK",
            "Connected",
            "Disconnected",
            "Signal: {signal}% • IP: {ip} • Gateway: {gateway}",
            "Disconnect",
            "AVAILABLE NETWORKS",
            "Refresh",
            "Scanning...",
            "Unknown Network",
            "Open",
            "Signal: {sub}",
            "Connect",
            "Wired Network (Ethernet)",
            "Ethernet Interface",
            "Status: {status} • MAC: {mac} • Driver: {driver}",
            "Properties",
            "Virtual Private Network (VPN)",
            "VPN Connection",
            "Secure encrypted network tunnel (WireGuard / OpenVPN)",
            "Mobile Hotspot and Airplane Mode",
            "Mobile Hotspot",
            "Network Name: {name} • Wi-Fi Sharing",
            "Airplane Mode",
            "Disables Wi-Fi, Bluetooth and all wireless communication",
            "Advanced Network & Hardware Details",
            "IPv4 Address:",
            "Subnet Mask:",
            "Gateway:",
            "DNS Servers:",
            "Physical MAC:",
            "Hardware Adapter:",
            "Kernel Driver:",
            "Connection Type:",
            "Connect to Network",
            "Enter Wi-Fi password for '{ssid}':",
        ]

        for lang in CATALOG.keys():
            set_language(lang)
            for key in network_keys:
                self.assertIn(
                    key,
                    CATALOG[lang],
                    f"Language '{lang}' is missing translation catalog entry for key '{key}'",
                )
                trans = _(key)
                self.assertTrue(
                    bool(trans),
                    f"Translation for '{key}' in '{lang}' returned empty string",
                )

        set_language("tr")


if __name__ == "__main__":
    unittest.main()
