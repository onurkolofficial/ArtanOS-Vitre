import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestVitreServices(unittest.TestCase):
    def test_imports(self):
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.event_bus import bus
        from src.vitre_shell.services.audio import audio_service
        from src.vitre_shell.services.network import network_service
        from src.vitre_shell.services.bluetooth import bluetooth_service
        from src.vitre_shell.services.battery import battery_service
        from src.vitre_shell.services.brightness import brightness_service
        from src.vitre_shell.services.notifications import notification_service
        from src.vitre_shell.services.apps_manager import apps_manager
        from src.vitre_shell.services.system_info import system_info_service
        from src.vitre_shell.services.wallpaper_service import wallpaper_service
        from src.vitre_shell.services.package_manager import package_manager
        from src.vitre_shell.services.session import session_service

        self.assertIsNotNone(config)
        self.assertIsNotNone(bus)
        self.assertIsInstance(wallpaper_service.wallpapers, list)
        self.assertIsInstance(apps_manager.apps, list)

    def test_config_load(self):
        from src.vitre_shell.core.config import config
        theme = config.get("theme", "accent_color")
        self.assertTrue(bool(theme))

    def test_main_import(self):
        from src.vitre_shell.main import Desktop, main
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.core.config import config
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if not app:
            app = QApplication(sys.argv)

        theme = Theme(config)
        bridge = ServiceBridge(poll_ms=1000)
        desktop = Desktop(bridge, theme)
        self.assertIsNotNone(desktop)
        self.assertIsNotNone(desktop.wallpaper)
        self.assertIsNotNone(desktop.launcher)
        desktop.close()


if __name__ == "__main__":
    unittest.main()
