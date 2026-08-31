"""
Test Suite for Artan Linux Hardware Services, Settings Views, and Shell Reactive Sync.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.services.network import network_service
from src.vitre_shell.services.bluetooth import bluetooth_service
from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.services.brightness import brightness_service
from src.vitre_shell.services.battery import battery_service
from src.vitre_shell.services.system_info import system_info_service
from src.vitre_shell.services.wallpaper_service import wallpaper_service


class TestHardwareServices(unittest.TestCase):

    def test_config_subscription_and_sync(self):
        changes = []
        def handler(k, v):
            changes.append((k, v))

        config.subscribe(handler)
        config.set("theme.mode", "dark")
        self.assertIn(("theme.mode", "dark"), changes)

        config.set("panel.mode", "dual")
        self.assertIn(("panel.mode", "dual"), changes)
        config.unsubscribe(handler)

    def test_network_service(self):
        self.assertIsNotNone(network_service.ssid)
        info = network_service.get_detailed_info()
        self.assertIn("ipv4", info)
        self.assertIn("gateway", info)
        self.assertIn("adapter", info)
        self.assertIn("driver", info)

    def test_bluetooth_service(self):
        adapter = bluetooth_service.get_adapter_info()
        self.assertIn("mac", adapter)
        self.assertIn("name", adapter)
        self.assertIn("version", adapter)
        self.assertIsInstance(bluetooth_service.devices, list)

    def test_audio_service(self):
        sinks = audio_service.get_sinks()
        self.assertTrue(len(sinks) > 0)
        sources = audio_service.get_sources()
        self.assertTrue(len(sources) > 0)
        self.assertTrue(0 <= audio_service.volume <= 100)

    def test_brightness_service(self):
        self.assertTrue(0 <= brightness_service.brightness <= 100)
        brightness_service.set_brightness(80, show_osd=False)
        self.assertEqual(brightness_service.brightness, 80)
        brightness_service.set_night_light(True, 4500)
        self.assertTrue(brightness_service.night_light_enabled)
        brightness_service.set_night_light(False)
        self.assertFalse(brightness_service.night_light_enabled)

    def test_battery_service(self):
        self.assertTrue(0 <= battery_service.percentage <= 100)
        self.assertIn(battery_service.power_profile, ["power-saver", "balanced", "performance"])
        battery_service.set_profile("balanced")
        self.assertEqual(battery_service.power_profile, "balanced")

    def test_system_info_service(self):
        stats = system_info_service.get_stats()
        self.assertIn("os_name", stats)
        self.assertIn("kernel", stats)
        self.assertIn("cpu_model", stats)
        self.assertIn("gpu_name", stats)
        self.assertIn("mem_total_mb", stats)
        self.assertIn("disk_total_gb", stats)
        self.assertIn("uptime", stats)

    def test_wallpaper_service(self):
        self.assertIsNotNone(wallpaper_service.current_wallpaper)
        self.assertIsInstance(wallpaper_service.wallpapers, list)


if __name__ == "__main__":
    unittest.main()
