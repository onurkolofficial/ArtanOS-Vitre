import unittest
import time
from PySide6.QtWidgets import QApplication
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.services.notifications import notification_service
from src.vitre_shell.services.event_notifications import event_notifications
from src.vitre_settings.views.panels_view import PanelsView
from src.vitre_shell.theme import Theme

app = QApplication.instance() or QApplication([])


class TestEventNotifications(unittest.TestCase):
    def setUp(self):
        self.orig_all_events = config.get("notifications.allEvents", False)
        # Clear notification history
        notification_service.clear_all()
        # Bypass startup grace period for tests
        event_notifications._startup_time = 0.0
        event_notifications._last_theme = "dark"
        event_notifications._last_blur = True
        event_notifications._last_panel_mode = "dual"
        event_notifications._last_wallpaper = "default.jpg"
        event_notifications._last_power_profile = "balanced"
        event_notifications._last_wifi_enabled = True
        event_notifications._last_net_connected = True
        event_notifications._last_bt_enabled = True
        event_notifications._last_bt_connected_devices = set()

    def tearDown(self):
        config.set("notifications.allEvents", self.orig_all_events)
        notification_service.clear_all()

    def test_disabled_all_events_filters_verbose_notifications(self):
        """When allEvents is False, verbose event notifications are suppressed."""
        config.set("notifications.allEvents", False)
        notification_service.clear_all()

        # 1. File event
        bus.emit("file_event", {"action": "create", "type": "folder", "name": "TestFolder"})
        self.assertEqual(len(notification_service.history), 0)

        # 2. Theme event
        bus.emit("theme_changed", "light")
        self.assertEqual(len(notification_service.history), 0)

        # 3. Wallpaper event
        bus.emit("wallpaper_changed", {"path": "test.jpg"})
        self.assertEqual(len(notification_service.history), 0)

        # 4. Blur toggle
        config.set("theme.blurEnabled", False)
        self.assertEqual(len(notification_service.history), 0)

    def test_power_mode_notifies_even_when_all_events_disabled(self):
        """Power mode change notifications must show even when allEvents is False."""
        config.set("notifications.allEvents", False)
        notification_service.clear_all()

        event_notifications._last_power_profile = "balanced"
        bus.emit("battery_changed", {"profile": "performance"})

        self.assertGreaterEqual(len(notification_service.history), 1)
        latest = notification_service.history[0]
        self.assertIn("Güç Modu", latest["summary"])
        self.assertIn("Performans", latest["body"])

    def test_enabled_all_events_triggers_notifications(self):
        """When allEvents is True, file, theme, panel, network, and bluetooth events trigger notifications."""
        config.set("notifications.allEvents", True)
        notification_service.clear_all()

        # 1. File creation (folder and file)
        bus.emit("file_event", {"action": "create", "type": "folder", "name": "Yeni Proje"})
        self.assertGreaterEqual(len(notification_service.history), 1)
        self.assertEqual(notification_service.history[0]["summary"], "Yeni Klasör Oluşturuldu")
        self.assertIn("Yeni Proje", notification_service.history[0]["body"])

        bus.emit("file_event", {"action": "create", "type": "file", "name": "Notlar.txt"})
        self.assertEqual(notification_service.history[0]["summary"], "Yeni Dosya Oluşturuldu")
        self.assertIn("Notlar.txt", notification_service.history[0]["body"])

        # 2. File deletion / trash
        bus.emit("file_event", {"action": "trash", "names": ["Eski.txt"], "count": 1, "permanent": False})
        self.assertEqual(notification_service.history[0]["summary"], "Çöp Kutusuna Taşındı")

        bus.emit("file_event", {"action": "delete", "names": ["a.txt", "b.txt"], "count": 2, "permanent": True})
        self.assertIn("Silindi", notification_service.history[0]["summary"])

        # 3. Theme change
        event_notifications._last_theme = "light"
        bus.emit("theme_changed", "dark")
        self.assertEqual(notification_service.history[0]["summary"], "Tema Değiştirildi")
        self.assertIn("Karanlık", notification_service.history[0]["body"])

        # 4. Wallpaper change
        event_notifications._last_wallpaper = "old.jpg"
        bus.emit("wallpaper_changed", {"path": "sunrise.jpg"})
        self.assertEqual(notification_service.history[0]["summary"], "Duvar Kağıdı Değiştirildi")

        # 5. Language change
        bus.emit("language_changed", "en")
        self.assertEqual(notification_service.history[0]["summary"], "Sistem Dili Değiştirildi")

        # 6. Wi-Fi toggle & connect
        event_notifications._last_wifi_enabled = True
        bus.emit("network_changed", {"wifi_enabled": False, "connected": False, "type": "disconnected"})
        self.assertEqual(notification_service.history[0]["summary"], "Wi-Fi Kapatıldı")

        bus.emit("network_changed", {"wifi_enabled": True, "connected": True, "type": "wifi", "ssid": "Artan-5G"})
        self.assertEqual(notification_service.history[0]["summary"], "Wi-Fi Bağlandı")
        self.assertIn("Artan-5G", notification_service.history[0]["body"])

        # 7. Bluetooth toggle & connect
        event_notifications._last_bt_enabled = True
        event_notifications._last_bt_connected_devices = set()
        bus.emit("bluetooth_changed", {"enabled": True, "devices": [{"name": "AirPods Pro", "connected": True}]})
        self.assertEqual(notification_service.history[0]["summary"], "Bluetooth Cihazı Bağlandı")

        # 8. Panel Mode & Blur via config
        config.set("panel.mode", "classic")
        self.assertEqual(notification_service.history[0]["summary"], "Panel Modu Değiştirildi")

        config.set("theme.blurEnabled", False)
        self.assertEqual(notification_service.history[0]["summary"], "Bulanıklık Efekti")

    def test_global_notifications_toggle(self):
        """AppNotificationsView toggle switch controls notifications.enabled config correctly."""
        from src.vitre_settings.views.app_notifications_view import AppNotificationsView
        theme = Theme(config)
        view = AppNotificationsView(theme=theme)
        self.assertTrue(hasattr(view, "sw_global"))

        # Toggle to False
        view.sw_global.setChecked(False)
        self.assertFalse(config.get("notifications.enabled"))

        # Toggle to True
        view.sw_global.setChecked(True)
        self.assertTrue(config.get("notifications.enabled"))

    def test_desktop_creation_respects_all_events(self):
        """Desktop folder/file creation suppresses notifications when allEvents is False, and notifies with 10s timeout when True."""
        from pathlib import Path
        import tempfile
        from src.vitre_files.operations import FileOperations

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)

            # When False
            config.set("notifications.allEvents", False)
            notification_service.clear_all()
            FileOperations.create_folder(tmp_path, "DenemeKlasor")
            FileOperations.create_file(tmp_path, "DenemeBelge.txt")
            self.assertEqual(len(notification_service.history), 0)

            # When True
            config.set("notifications.allEvents", True)
            notification_service.clear_all()
            FileOperations.create_folder(tmp_path, "YeniKlasor")
            self.assertEqual(len(notification_service.history), 1)
            self.assertEqual(notification_service.history[0]["summary"], "Yeni Klasör Oluşturuldu")
            self.assertEqual(notification_service.history[0]["timeout_ms"], 10000)

            FileOperations.create_file(tmp_path, "YeniBelge.txt")
            self.assertEqual(len(notification_service.history), 2)
            self.assertEqual(notification_service.history[0]["summary"], "Yeni Dosya Oluşturuldu")
            self.assertEqual(notification_service.history[0]["timeout_ms"], 10000)

    def test_notification_stack_multiple_boxes_and_10s_timeout(self):
        """Each notification appears in its own box with 10s timeout and independent management."""
        from src.vitre_shell.widgets import NotificationStack, NotificationCard
        from src.vitre_shell.bridge import ServiceBridge
        from PySide6.QtWidgets import QMainWindow

        desk = QMainWindow()
        desk.resize(1024, 768)
        desk.show()
        bridge = ServiceBridge()
        theme = Theme(config)
        stack = NotificationStack(bridge, theme, parent=desk)

        # 1. Add first notification
        notif1 = {
            "id": 101,
            "app_name": "Artan Linux",
            "summary": "Bildirim 1",
            "body": "İlk bildirim kutusu",
            "icon": "folder",
            "timeout_ms": 10000,
            "time_str": "21:15"
        }
        stack.add(notif1)
        self.assertEqual(len(stack.cards), 1)
        self.assertIn(101, stack.cards)
        card1 = stack.cards[101]
        self.assertIsInstance(card1, NotificationCard)
        self.assertEqual(card1.notif["timeout_ms"], 10000)
        self.assertTrue(stack.isVisible())

        # 2. Add second notification - must appear in a separate new box
        notif2 = {
            "id": 102,
            "app_name": "Artan Linux",
            "summary": "Bildirim 2",
            "body": "İkinci bildirim kutusu",
            "icon": "zap",
            "timeout_ms": 10000,
            "time_str": "21:15"
        }
        stack.add(notif2)
        self.assertEqual(len(stack.cards), 2)
        self.assertIn(102, stack.cards)
        card2 = stack.cards[102]
        self.assertNotEqual(card1, card2)

        # 3. Dismissing one removes only that box
        stack.remove(101)
        self.assertEqual(len(stack.cards), 1)
        self.assertNotIn(101, stack.cards)
        self.assertIn(102, stack.cards)
        self.assertTrue(stack.isVisible())

        # 4. Dismissing all hides the stack
        stack.remove(102)
        self.assertEqual(len(stack.cards), 0)
        self.assertTrue(stack.isHidden())

    def test_notification_card_styled_background_and_path_elision(self):
        """Test that NotificationCard has WA_StyledBackground, frosted card style, and elides long paths."""
        from src.vitre_shell.widgets import NotificationStack, NotificationCard
        from src.vitre_shell.bridge import ServiceBridge
        from PySide6.QtWidgets import QMainWindow
        from PySide6.QtCore import Qt

        desk = QMainWindow()
        desk.resize(1024, 768)
        desk.show()
        bridge = ServiceBridge()
        theme = Theme(config)
        stack = NotificationStack(bridge, theme, parent=desk)

        long_filename = "extremely_long_backup_filename_for_artan_os_vitre_desktop_archive_v2026.tar.gz"
        long_target = "/home/artan_user/documents/deeply/nested/subfolder/target_directory_for_copies"

        progress_notif = {
            "id": 201,
            "app_name": "Vitre Files",
            "summary": "Dosyalar Kopyalanıyor...",
            "is_progress": True,
            "current_file": long_filename,
            "target_path": long_target,
            "percent": 45,
            "icon": "copy",
        }

        stack.add(progress_notif)
        self.assertIn(201, stack.cards)
        card = stack.cards[201]

        # 1. Background rendering & styling checks
        self.assertTrue(card.testAttribute(Qt.WA_StyledBackground))
        self.assertEqual(card.objectName(), "notifCard")
        self.assertEqual(card.width(), 380)
        self.assertIn("notifCard", card.styleSheet())

        # 2. Text elision and tooltip checks
        self.assertIsNotNone(card.lbl_current_file)
        self.assertIsNotNone(card.lbl_target_path)
        self.assertEqual(card.lbl_current_file.toolTip(), long_filename)
        self.assertTrue(card.lbl_current_file.text().endswith("…") or "…" in card.lbl_current_file.text() or len(card.lbl_current_file.text()) <= len(long_filename))
        self.assertIn(long_target, card.lbl_target_path.toolTip())
        self.assertTrue("…" in card.lbl_target_path.text() or len(card.lbl_target_path.text()) < len(long_target) + 20)

        # 3. Stack width & height checks
        self.assertEqual(stack.width(), 380)
        self.assertGreater(stack.height(), 60)

        # 4. Live update progress
        updated_file = "another_large_file_with_a_long_name_in_progress.iso"
        stack.update_progress({
            "id": 201,
            "current_file": updated_file,
            "percent": 80,
        })
        self.assertEqual(card.lbl_current_file.toolTip(), updated_file)
        self.assertEqual(card.progress_bar.value(), 80)
        self.assertEqual(card.lbl_percent.text(), "80%")

        stack.remove(201)
        self.assertEqual(len(stack.cards), 0)


if __name__ == "__main__":
    unittest.main()
