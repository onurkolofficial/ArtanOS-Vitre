# -*- coding: utf-8 -*-
"""
Unit tests for Quick Settings Wi-Fi inline password entry, connecting spinner animation,
and connected state feedback/transition.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QLineEdit
from PySide6.QtCore import Qt

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.components.quick_settings import (
    QuickSettingsFlyout,
    _WifiNetworkRow,
    _WifiSpinner,
)
from src.vitre_shell.services.network import network_service, NetworkService


class DummyBridge:
    def toggle_wifi(self, enabled=None):
        network_service.toggle_wifi(enabled)

    def toggle_bluetooth(self):
        pass

    def toggle_night_light(self):
        return True

    def set_volume(self, val):
        pass

    def set_brightness(self, val):
        pass

    def toggle_mute(self, show_osd=False):
        pass

    def launch_app(self, cmd):
        pass

    def set_battery_profile(self, profile):
        pass


class TestQuickSettingsWifiConnect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def setUp(self):
        self._orig_wifi_enabled = network_service._wifi_enabled
        self._orig_user_disabled = network_service._user_disabled_wifi
        self._orig_has_wifi_hw = network_service._has_wifi_hw
        self._orig_connected = network_service._connected
        self._orig_conn_type = network_service._connection_type
        self._orig_ssid = network_service._ssid
        self._orig_wifi_connected = network_service._wifi_connected
        self._orig_wifi_ssid = network_service._wifi_ssid
        self._orig_networks = list(network_service._available_networks)

        network_service._has_wifi_hw = True
        network_service._user_disabled_wifi = False
        network_service._wifi_enabled = True
        network_service._connected = False
        network_service._connection_type = "disconnected"
        network_service._ssid = "Bağlantı Yok"
        network_service._wifi_connected = False
        network_service._wifi_ssid = ""
        network_service._available_networks = [
            {
                "ssid": "HomeFiber-5G",
                "signal": 88,
                "security": "WPA2",
                "connected": False,
                "band": "5 GHz",
                "saved": False,
            },
            {
                "ssid": "CafeGuest",
                "signal": 62,
                "security": "Açık",
                "connected": False,
                "band": "2.4 GHz",
                "saved": False,
            },
            {
                "ssid": "OfficeNet",
                "signal": 74,
                "security": "WPA3",
                "connected": False,
                "band": "5 GHz",
                "saved": False,
            },
        ]

        self.flyout = QuickSettingsFlyout(DummyBridge(), self.theme)
        self.flyout.show()
        self.flyout.stack.setCurrentWidget(self.flyout.subpage_wifi)
        self.subpage = self.flyout.subpage_wifi
        self.subpage.refresh_data()
        self.app.processEvents()

    def tearDown(self):
        self.subpage.reset_transient_state()
        self.flyout.close()
        self.flyout.deleteLater()

        network_service._wifi_enabled = self._orig_wifi_enabled
        network_service._user_disabled_wifi = self._orig_user_disabled
        network_service._has_wifi_hw = self._orig_has_wifi_hw
        network_service._connected = self._orig_connected
        network_service._connection_type = self._orig_conn_type
        network_service._ssid = self._orig_ssid
        network_service._wifi_connected = self._orig_wifi_connected
        network_service._wifi_ssid = self._orig_wifi_ssid
        network_service._available_networks = self._orig_networks

    def test_inline_password_opens_inside_selected_network_card(self):
        """Clicking Connect on a secured network expands the password input inside that network card."""
        row = self.subpage._network_rows["HomeFiber-5G"]
        other_row = self.subpage._network_rows["OfficeNet"]
        self.assertIsInstance(row, _WifiNetworkRow)
        self.assertTrue(row.password_panel.isHidden())

        # Click Connect on secured network -> inline password panel expands inside row
        row.btn_conn.click()
        self.app.processEvents()

        self.assertFalse(row.password_panel.isHidden())
        self.assertTrue(other_row.password_panel.isHidden())
        self.assertTrue(row.btn_conn.isHidden())
        self.assertEqual(row.txt_password.echoMode(), QLineEdit.EchoMode.Password)

        # Toggle password visibility
        row._eye_action.trigger()
        self.assertEqual(row.txt_password.echoMode(), QLineEdit.EchoMode.Normal)
        row._eye_action.trigger()
        self.assertEqual(row.txt_password.echoMode(), QLineEdit.EchoMode.Password)

        # Background set_state / refresh_data must preserve typed password draft
        row.txt_password.setText("secret123")
        self.subpage.set_state(True, "")
        self.app.processEvents()
        self.assertFalse(self.subpage._network_rows["HomeFiber-5G"].password_panel.isHidden())
        self.assertEqual(self.subpage._network_rows["HomeFiber-5G"].txt_password.text(), "secret123")

        # Expanding another network collapses the previous one
        other_row.btn_conn.click()
        self.app.processEvents()
        self.assertTrue(row.password_panel.isHidden())
        self.assertFalse(other_row.password_panel.isHidden())

        # Cancel collapses the password panel
        other_row.btn_cancel.click()
        self.app.processEvents()
        self.assertTrue(other_row.password_panel.isHidden())
        self.assertFalse(other_row.btn_conn.isHidden())

    def test_empty_password_shows_inline_validation_error(self):
        """Submitting an empty password on a secured network shows an error inside the card."""
        row = self.subpage._network_rows["HomeFiber-5G"]
        row.btn_conn.click()
        self.app.processEvents()

        row.btn_submit.click()
        self.app.processEvents()

        self.assertFalse(row.lbl_error.isHidden())
        self.assertTrue(bool(row.lbl_error.text()))
        self.assertIsNone(self.subpage._connecting_ssid)

    def test_connecting_spinner_and_connected_transition(self):
        """Connecting shows spinning circle animation, then connected feedback, then promotes to connected card."""
        captured_callbacks = []

        def fake_connect_async(ssid, password="", on_done=None):
            captured_callbacks.append((ssid, password, on_done))

        row = self.subpage._network_rows["HomeFiber-5G"]
        row.btn_conn.click()
        self.app.processEvents()
        row.txt_password.setText("supersecret")

        with patch.object(network_service, "connect_wifi_async", side_effect=fake_connect_async):
            row.btn_submit.click()
            self.app.processEvents()

            self.assertEqual(len(captured_callbacks), 1)
            self.assertEqual(captured_callbacks[0][0], "HomeFiber-5G")
            self.assertEqual(captured_callbacks[0][1], "supersecret")

            # Spinner must be visible and actively spinning during connection
            self.assertIsInstance(row.spinner, _WifiSpinner)
            self.assertFalse(row.spinner.isHidden())
            self.assertTrue(row.spinner.is_spinning())
            self.assertFalse(row.lbl_connecting.isHidden())
            self.assertFalse(row.txt_password.isEnabled())

            # Verify spinner angle advances on tick
            angle_before = row.spinner._angle
            row.spinner._on_tick()
            self.assertNotEqual(row.spinner._angle, angle_before)

            # Simulate async success from NetworkService
            network_service._connected = True
            network_service._connection_type = "wifi"
            network_service._ssid = "HomeFiber-5G"
            network_service._wifi_connected = True
            network_service._wifi_ssid = "HomeFiber-5G"
            network_service._signal_strength = 88
            captured_callbacks[0][2](True, "")
            self.app.processEvents()

            # Spinner stops and row shows "Connected" feedback before promotion
            self.assertFalse(row.spinner.is_spinning())
            self.assertTrue(row.spinner.isHidden())
            self.assertTrue(row._connected_feedback)
            self.assertFalse(row.connected_badge.isHidden())
            self.assertEqual(self.flyout.tile_wifi.sub_lbl.text(), "HomeFiber-5G")

            # Finish transition -> network moves into top connected_card
            self.subpage._on_connected_transition_done()
            self.app.processEvents()

            self.assertFalse(self.subpage.connected_card.isHidden())
            self.assertEqual(self.subpage.active_ssid_lbl.text(), "HomeFiber-5G")
            self.assertNotIn("HomeFiber-5G", self.subpage._network_rows)

    def test_failed_connection_keeps_password_box_open_with_error(self):
        """Wrong password stops spinner, keeps the inline password panel open, and shows error message."""
        captured_callbacks = []

        def fake_connect_async(ssid, password="", on_done=None):
            captured_callbacks.append((ssid, password, on_done))

        row = self.subpage._network_rows["HomeFiber-5G"]
        row.btn_conn.click()
        self.app.processEvents()
        row.txt_password.setText("wrongpass")

        with patch.object(network_service, "connect_wifi_async", side_effect=fake_connect_async):
            row.btn_submit.click()
            self.app.processEvents()

            self.assertTrue(row.spinner.is_spinning())

            captured_callbacks[0][2](False, "Hatalı şifre. Lütfen tekrar deneyin.")
            self.app.processEvents()

            self.assertFalse(row.spinner.is_spinning())
            self.assertTrue(row.spinner.isHidden())
            self.assertFalse(row.password_panel.isHidden())
            self.assertTrue(row.txt_password.isEnabled())
            self.assertFalse(row.lbl_error.isHidden())
            self.assertIn("Hatalı şifre", row.lbl_error.text())

    def test_open_network_connects_directly_with_spinner(self):
        """Open Wi-Fi networks skip password entry and start connecting immediately with spinner."""
        captured = []

        def fake_connect_async(ssid, password="", on_done=None):
            captured.append((ssid, password, on_done))

        open_row = self.subpage._network_rows["CafeGuest"]
        with patch.object(network_service, "connect_wifi_async", side_effect=fake_connect_async):
            open_row.btn_conn.click()
            self.app.processEvents()

        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], "CafeGuest")
        self.assertEqual(captured[0][1], "")
        self.assertTrue(open_row.password_panel.isHidden())
        self.assertTrue(open_row.spinner.is_spinning())

    def test_network_service_tracks_wifi_alongside_ethernet(self):
        """When both Ethernet and Wi-Fi are active, NetworkService preserves Ethernet primary while tracking wifi_connected."""
        svc = NetworkService.__new__(NetworkService)
        svc._has_nmcli = True
        svc._has_rfkill = False
        svc._has_wifi_hw = True
        svc._has_ethernet_hw = True
        svc._ethernet_device = "eth0"
        svc._wifi_device = "wlan0"
        svc._ethernet_speed = ""
        svc._ethernet_ip = ""
        svc._user_disabled_wifi = False
        svc._wifi_enabled = True
        svc._user_disabled_ethernet = False
        svc._ethernet_enabled = True
        svc._ethernet_connected = True
        svc._connected = False
        svc._connection_type = "disconnected"
        svc._ssid = ""
        svc._wifi_connected = False
        svc._wifi_ssid = ""
        svc._signal_strength = 0
        svc._airplane_mode = False
        svc._hotspot_enabled = False
        svc._hotspot_ssid = "ArtanOS-Hotspot"
        svc._hotspot_password = "12345678"
        svc._available_networks = []
        svc._wifi_scan_in_progress = False
        svc._wifi_connect_in_progress = False
        svc._last_connect_error = ""

        def fake_check_output(cmd, text=True, timeout=1.5):
            if "general" in cmd:
                return "connected:full:enabled\n"
            if "--active" in cmd:
                return "802-3-ethernet:Wired connection 1:eth0\n802-11-wireless:HomeFiber-5G:wlan0\n"
            return ""

        with patch.object(svc, "_detect_hardware"), \
             patch.object(svc, "_get_ip_for_iface", return_value="192.168.1.50"), \
             patch("src.vitre_shell.services.network.subprocess.check_output", side_effect=fake_check_output):
            svc.refresh()

        self.assertEqual(svc.connection_type, "ethernet")
        self.assertTrue(svc.wifi_connected)
        self.assertEqual(svc.wifi_ssid, "HomeFiber-5G")


if __name__ == "__main__":
    unittest.main()
