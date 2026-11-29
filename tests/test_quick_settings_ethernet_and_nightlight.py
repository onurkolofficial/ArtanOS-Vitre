import unittest
import os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

# Ensure headless Qt
os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication([])

from src.vitre_shell.services.network import NetworkService
from src.vitre_shell.services.bluetooth import BluetoothService
from src.vitre_shell.components.panels.widgets import StatusPill
from src.vitre_shell.components.quick_settings import QuickSettingsFlyout
from src.vitre_shell.components.night_light import NightLightOverlay
from src.vitre_ui import VitreTheme, SvgIconHelper


class MockBridge:
    def __init__(self):
        pass
    def toggle_wifi(self, enabled=None):
        from src.vitre_shell.services.network import network_service
        network_service.toggle_wifi(enabled)
    def toggle_bluetooth(self): pass
    def toggle_night_light(self): return True
    def set_volume(self, val): pass
    def set_brightness(self, val): pass
    def toggle_mute(self, show_osd=False): pass
    def launch_app(self, cmd): pass
    def set_battery_profile(self, p): pass


class TestQuickSettingsEthernetAndNightLight(unittest.TestCase):
    def setUp(self):
        self.theme = VitreTheme.current()
        self.bridge = MockBridge()

    def test_svg_ethernet_icons_exist(self):
        """Ethernet icons must be registered and generate valid QPixmaps."""
        pm_on = SvgIconHelper.pixmap("ethernet", "#ffffff", 14)
        pm_off = SvgIconHelper.pixmap("ethernet_off", "#94a3b8", 14)
        self.assertFalse(pm_on.isNull(), "ethernet icon should render a valid pixmap")
        self.assertFalse(pm_off.isNull(), "ethernet_off icon should render a valid pixmap")

    def test_network_service_no_mock_data_and_persistent_wifi_off(self):
        """NetworkService must not contain hardcoded demo SSIDs and must respect user Wi-Fi off preference."""
        net = NetworkService()
        # Verify no fake networks
        fake_ssids = {"Artan Linux-Secure-5G", "Home-Network-2.4G", "Office_Guest"}
        available_ssids = {n.get("ssid") for n in net.available_networks}
        self.assertTrue(fake_ssids.isdisjoint(available_ssids), "Mock demo SSIDs must not be injected")

        # Turn Wi-Fi off
        net.toggle_wifi(False)
        self.assertFalse(net.wifi_enabled, "Wi-Fi should be disabled after toggle_wifi(False)")

        # Subsequent refresh should NOT turn Wi-Fi back on
        net.refresh()
        self.assertFalse(net.wifi_enabled, "Wi-Fi must remain disabled after refresh() when user turned it off")

    def test_bluetooth_service_no_mock_devices(self):
        """BluetoothService must not contain hardcoded Sony or Galaxy devices."""
        bt = BluetoothService()
        fake_names = {"Sony WH-1000XM5", "Logitech MX Master 3S", "Galaxy S24 Ultra"}
        dev_names = {d.get("name") for d in bt.devices}
        nearby_names = {d.get("name") for d in bt.nearby_devices}
        self.assertTrue(fake_names.isdisjoint(dev_names), "Mock paired devices must not be injected")
        self.assertTrue(fake_names.isdisjoint(nearby_names), "Mock nearby devices must not be injected")

    def test_status_pill_ethernet_icon(self):
        """StatusPill must show ethernet icon when connection_type is ethernet."""
        pill = StatusPill(self.theme, self.bridge)
        state = {
            "network": {
                "wifi_enabled": False,
                "airplane_mode": False,
                "hotspot_enabled": False,
                "type": "ethernet",
                "connected": True,
                "ssid": "Ethernet"
            },
            "bluetooth": {"enabled": False, "devices": []},
            "audio": {"volume": 70, "muted": False},
            "battery": {"present": True, "percentage": 90, "charging": False}
        }
        pill.update_state(state)
        self.assertEqual(pill._connection_type, "ethernet")
        self.assertTrue(pill._connected)
        self.assertIn("Ethernet", pill.wifi_icon.toolTip())

    def test_quick_settings_flyout_ethernet_and_bt(self):
        """QuickSettingsFlyout must always keep tile_wifi as Wi-Fi on main grid, and provide Ethernet card in WifiSubPage."""
        qs = QuickSettingsFlyout(self.bridge, self.theme)
        state = {
            "network": {
                "wifi_enabled": False,
                "airplane_mode": False,
                "hotspot_enabled": False,
                "type": "ethernet",
                "connected": True,
                "ssid": "Ethernet"
            },
            "bluetooth": {
                "enabled": True,
                "devices": [{"mac": "00:11:22:33:44:55", "name": "RealHeadset", "connected": True}]
            },
            "audio": {"volume": 50, "muted": False},
            "brightness": {"value": 80, "night_light": False},
            "battery": {"present": True, "percentage": 85, "charging": False}
        }
        qs.update_state(state)
        # Wi-Fi tile on the main grid must strictly remain Wi-Fi
        self.assertEqual(qs.tile_wifi.title_lbl.text(), "Wi-Fi")
        self.assertEqual(qs.tile_wifi.icon_name, "wifi_off")
        # Bluetooth tile should show the real connected device
        self.assertEqual(qs.tile_bt.sub_lbl.text(), "RealHeadset")

        # Open Wi-Fi subpage and verify Ethernet card
        qs.show_subpage("wifi")
        subpage = qs.subpage_wifi
        self.assertTrue(hasattr(subpage, "ethernet_card"))
        # Ethernet toggle check
        from src.vitre_shell.services.network import network_service
        initial_eth = network_service.ethernet_enabled
        network_service.toggle_ethernet(not initial_eth)
        self.assertEqual(network_service.ethernet_enabled, not initial_eth)
        network_service.toggle_ethernet(initial_eth)
        self.assertEqual(network_service.ethernet_enabled, initial_eth)

    def test_night_light_overlay_top_level_and_flags(self):
        """NightLightOverlay must be a top-level click-through window staying on top."""
        overlay = NightLightOverlay(None)
        flags = overlay.windowFlags()
        self.assertTrue(bool(flags & Qt.WindowType.FramelessWindowHint))
        self.assertTrue(bool(flags & Qt.WindowType.WindowStaysOnTopHint))
        self.assertTrue(bool(flags & Qt.WindowType.WindowTransparentForInput))
        self.assertTrue(overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        # Arvit uses this stable title to pin the tint above every other surface.
        self.assertEqual(overlay.windowTitle(), "vitre-night-light-overlay")

        # Activating night light
        overlay.set_night_light(True, 3200)
        self.assertTrue(overlay.night_light_enabled)
        self.assertEqual(overlay.temperature, 3200)
        self.assertTrue(overlay.isVisible())
        overlay.close()

    def test_wifi_toggle_sync_and_persistence(self):
        """Wi-Fi toggle from flyout and subpage must stay synchronized and persist across updates."""
        from src.vitre_shell.services.network import network_service
        qs = QuickSettingsFlyout(self.bridge, self.theme)

        # 1. Toggle via flyout (long press simulation)
        network_service.toggle_wifi(False)
        self.assertFalse(network_service.wifi_enabled)
        qs._toggle_wifi(True)
        self.assertTrue(network_service.wifi_enabled)
        self.assertTrue(qs.tile_wifi.active)

        # 2. Enter subpage and verify switch is checked
        qs.show_subpage("wifi")
        self.assertTrue(qs.subpage_wifi.toggle.isChecked())

        # 3. Toggle via subpage switch
        qs.subpage_wifi.toggle.click()
        self.assertFalse(network_service.wifi_enabled)
        self.assertFalse(qs.tile_wifi.active)
        self.assertFalse(qs.subpage_wifi.toggle.isChecked())

        # 4. Toggle back ON via subpage switch
        qs.subpage_wifi.toggle.click()
        self.assertTrue(network_service.wifi_enabled)
        self.assertTrue(qs.tile_wifi.active)
        self.assertTrue(qs.subpage_wifi.toggle.isChecked())

        # 5. update_state must preserve enabled state even if adapter not found
        qs.update_state({
            "network": {
                "wifi_enabled": True,
                "airplane_mode": False,
                "hotspot_enabled": False,
                "type": "ethernet",
                "connected": True,
                "ssid": "Ethernet",
                "has_wifi_hw": False
            }
        })
        self.assertTrue(qs.tile_wifi.active)
        self.assertTrue(qs.subpage_wifi.toggle.isChecked())


if __name__ == "__main__":
    unittest.main()
