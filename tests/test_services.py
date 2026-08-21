import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestLinOS(unittest.TestCase):
    def test_imports(self):
        from src.linos_shell.core.config import config
        from src.linos_shell.core.event_bus import bus
        from src.linos_shell.services.audio import audio_service
        from src.linos_shell.services.network import network_service
        from src.linos_shell.services.bluetooth import bluetooth_service
        from src.linos_shell.services.battery import battery_service
        from src.linos_shell.services.brightness import brightness_service
        from src.linos_shell.services.notifications import notification_service
        from src.linos_shell.services.apps_manager import apps_manager
        from src.linos_shell.services.system_info import system_info_service
        from src.linos_shell.services.wallpaper_service import wallpaper_service
        from src.linos_shell.services.package_manager import package_manager
        from src.linos_shell.services.session import session_service

        self.assertIsNotNone(config)
        self.assertIsNotNone(bus)
        self.assertIsInstance(wallpaper_service.wallpapers, list)
        self.assertIsInstance(apps_manager.apps, list)

    def test_config_load(self):
        from src.linos_shell.core.config import config
        theme = config.get("theme", "accent_color")
        self.assertTrue(bool(theme))

    def test_system_info(self):
        from src.linos_shell.services.system_info import system_info_service
        info = system_info_service.get_stats()
        self.assertIn("os_name", info)
        self.assertIn("kernel", info)

if __name__ == "__main__":
    unittest.main()
