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

        # Test workspace switch triggers notification
        config.set("notifications.allEvents", True)
        notifs = []
        desktop.bridge.notification_popup.connect(lambda n: notifs.append(n))
        target_ws = (desktop.window_manager.active_workspace + 1) % 4
        desktop.set_workspace(target_ws)
        self.assertEqual(desktop.window_manager.active_workspace, target_ws)
        self.assertTrue(len(notifs) > 0)
        self.assertIn(str(target_ws + 1), notifs[-1]["body"])


    def test_neofetch_service(self):
        from src.vitre_shell.services.neofetch import neofetch_service
        info = neofetch_service.get_info()
        self.assertIsInstance(info, dict)
        self.assertIn("user", info)
        self.assertIn("hostname", info)
        self.assertIn("os", info)
        self.assertIn("kernel", info)
        self.assertIn("de", info)
        self.assertIn("wm", info)
        self.assertIn("cpu", info)
        self.assertIn("gpu", info)
        self.assertIn("mem_used_mb", info)
        self.assertIn("mem_total_mb", info)

        plain = neofetch_service.render_plain_text()
        self.assertIn("Artan Linux", plain)
        self.assertIn("Kernel:", plain)
        self.assertNotIn("\033[", plain)

        colored = neofetch_service.render_cli(colorize=True)
        self.assertIn("\033[", colored)
        self.assertIn("OS", colored)

    def test_neofetch_card_widget(self):
        from PySide6.QtWidgets import QApplication
        from src.vitre_settings.views.about_view import NeofetchCard, ArtanPrismLogoWidget, NeofetchPaletteWidget
        app = QApplication.instance()
        if not app:
            app = QApplication(sys.argv)

        card = NeofetchCard()
        self.assertIsNotNone(card)
        self.assertIsNotNone(card.lbl_user_host)
        self.assertIsNotNone(card.mem_bar)
        self.assertGreaterEqual(card.mem_bar.value(), 0)

        # Test copy action
        card._on_copy_text()
        clipboard = QApplication.clipboard()
        if clipboard:
            self.assertIn("Artan Linux", clipboard.text())

        # Test refresh
        card.refresh_data()
        self.assertTrue(bool(card.lbl_user_host.text()))

        logo = ArtanPrismLogoWidget(80)
        self.assertEqual(logo.width(), 80)
        palette = NeofetchPaletteWidget()
        self.assertEqual(palette.height(), 34)

    def test_bridge_show_notification(self):
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.services.notifications import notification_service

        bridge = ServiceBridge(poll_ms=10000)
        received_popups = []
        bridge.notification_popup.connect(lambda n: received_popups.append(n))

        bridge.show_notification({
            "app_name": "Test App",
            "summary": "Workspace Switched",
            "body": "Switched to Workspace 2",
            "timeout_ms": 2000
        })

        self.assertTrue(len(received_popups) > 0)
        last_popup = received_popups[-1]
        self.assertEqual(last_popup["app_name"], "Test App")
        self.assertEqual(last_popup["summary"], "Workspace Switched")
        self.assertEqual(last_popup["body"], "Switched to Workspace 2")


if __name__ == "__main__":
    unittest.main()

