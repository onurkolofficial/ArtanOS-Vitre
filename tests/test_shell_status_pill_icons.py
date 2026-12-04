# -*- coding: utf-8 -*-
"""Tests for status-pill / quick-settings icon level logic."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

_QAPP = QApplication.instance() or QApplication([])

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.components.panels.widgets import StatusPill
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config


class _DummyBridge:
    def toggle_wifi(self, enabled=None):
        pass


class TestIconLevelMapping(unittest.TestCase):
    def test_volume_icon_levels(self):
        self.assertEqual(SvgIconHelper.volume_icon_name(0, False), "volume_mute")
        self.assertEqual(SvgIconHelper.volume_icon_name(0, True), "volume_mute")
        self.assertEqual(SvgIconHelper.volume_icon_name(10, False), "volume_low")
        self.assertEqual(SvgIconHelper.volume_icon_name(33, False), "volume_low")
        self.assertEqual(SvgIconHelper.volume_icon_name(34, False), "volume_medium")
        self.assertEqual(SvgIconHelper.volume_icon_name(66, False), "volume_medium")
        self.assertEqual(SvgIconHelper.volume_icon_name(67, False), "volume_high")
        self.assertEqual(SvgIconHelper.volume_icon_name(100, False), "volume_high")

    def test_wifi_icon_levels(self):
        # Disabled / not connected -> slashed wifi
        self.assertEqual(SvgIconHelper.wifi_icon_name(80, connected=False, enabled=True), "wifi_off")
        self.assertEqual(SvgIconHelper.wifi_icon_name(80, connected=True, enabled=False), "wifi_off")
        self.assertEqual(SvgIconHelper.wifi_icon_name(80, connected=False, enabled=False), "wifi_off")
        # Connected levels
        self.assertEqual(SvgIconHelper.wifi_icon_name(10, connected=True, enabled=True), "wifi_low")
        self.assertEqual(SvgIconHelper.wifi_icon_name(33, connected=True, enabled=True), "wifi_low")
        self.assertEqual(SvgIconHelper.wifi_icon_name(34, connected=True, enabled=True), "wifi_medium")
        self.assertEqual(SvgIconHelper.wifi_icon_name(66, connected=True, enabled=True), "wifi_medium")
        self.assertEqual(SvgIconHelper.wifi_icon_name(67, connected=True, enabled=True), "wifi_high")
        self.assertEqual(SvgIconHelper.wifi_icon_name(100, connected=True, enabled=True), "wifi_high")


class TestStatusPillWifiIcon(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.bridge = _DummyBridge()

    def _pill(self, network):
        state = {
            "network": network,
            "bluetooth": {"enabled": False, "devices": []},
            "audio": {"volume": 70, "muted": False},
            "battery": {"present": True, "percentage": 88, "charging": False},
        }
        pill = StatusPill(self.theme, self.bridge)
        pill.update_state(state)
        return pill

    def test_wifi_enabled_not_connected_shows_wifi_off(self):
        pill = self._pill({
            "wifi_enabled": True,
            "wifi_connected": False,
            "signal": 0,
            "type": "wifi",
            "connected": False,
            "ssid": "Bağlantı Yok",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "wifi_off")
        self.assertIn("Wi-Fi", pill.wifi_icon.toolTip())

    def test_wifi_connected_low_signal_shows_wifi_low(self):
        pill = self._pill({
            "wifi_enabled": True,
            "wifi_connected": True,
            "signal": 20,
            "type": "wifi",
            "connected": True,
            "ssid": "MyWiFi",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "wifi_low")

    def test_wifi_connected_medium_signal_shows_wifi_medium(self):
        pill = self._pill({
            "wifi_enabled": True,
            "wifi_connected": True,
            "signal": 50,
            "type": "wifi",
            "connected": True,
            "ssid": "MyWiFi",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "wifi_medium")

    def test_wifi_connected_high_signal_shows_wifi_high(self):
        pill = self._pill({
            "wifi_enabled": True,
            "wifi_connected": True,
            "signal": 90,
            "type": "wifi",
            "connected": True,
            "ssid": "MyWiFi",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "wifi_high")

    def test_wifi_disabled_shows_wifi_off(self):
        pill = self._pill({
            "wifi_enabled": False,
            "wifi_connected": False,
            "signal": 0,
            "type": "wifi",
            "connected": False,
            "ssid": "Kapalı",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "wifi_off")

    def test_ethernet_connected_shows_ethernet(self):
        pill = self._pill({
            "wifi_enabled": False,
            "wifi_connected": False,
            "signal": 0,
            "type": "ethernet",
            "connected": True,
            "ssid": "Ethernet",
            "airplane_mode": False,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "ethernet")

    def test_airplane_mode_shows_airplane(self):
        pill = self._pill({
            "wifi_enabled": False,
            "wifi_connected": False,
            "signal": 0,
            "type": "wifi",
            "connected": False,
            "ssid": "Uçak Modu",
            "airplane_mode": True,
            "hotspot_enabled": False,
        })
        self.assertEqual(pill._wifi_icon_name, "airplane")


if __name__ == "__main__":
    unittest.main()
