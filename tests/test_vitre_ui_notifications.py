# -*- coding: utf-8 -*-
"""
Tests for Vitre UI notification controls and surfaces:
- VitreNotifBadgeButton (Panel Notification Bell & Badge)
- VitreNotificationCard (Desktop Toast Notification Card)
- VitreNotificationItem (Notification Center Drawer Item Card)
- VitreNotificationStack (Desktop Toast Manager)
- Legacy compatibility aliases in vitre_shell
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.vitre_ui import (
    theme,
    VitreNotifBadgeButton,
    VitreNotificationCard,
    VitreNotificationItem,
    VitreNotificationStack,
)
from src.vitre_shell.components.panels.widgets import NotifBadgeButton
from src.vitre_shell.components.notifications import NotificationCard, NotificationStack
from src.vitre_shell.components.notification_center import NotifCardItem


class TestVitreNotifications(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication(sys.argv)
        else:
            cls.app = QApplication.instance()

    def test_vitre_notif_badge_button(self):
        """Test panel notification bell button and badge counter."""
        btn = VitreNotifBadgeButton(theme=theme)
        self.assertEqual(btn.unread_count, 0)
        self.assertFalse(btn.active)

        # Set unread notifications
        btn.set_unread(3)
        self.assertEqual(btn.unread_count, 3)

        # Toggle active highlight state
        btn.set_active(True)
        self.assertTrue(btn.active)

        btn.set_active(False)
        self.assertFalse(btn.active)

        # Subclass check for legacy NotifBadgeButton
        legacy_btn = NotifBadgeButton(theme=theme)
        self.assertIsInstance(legacy_btn, VitreNotifBadgeButton)
        legacy_btn.set_unread(5)
        self.assertEqual(legacy_btn.unread_count, 5)

    def test_vitre_notification_card(self):
        """Test desktop toast notification card structure and signals."""
        notif_data = {
            "id": 101,
            "app_name": "Test App",
            "summary": "Transfer Complete",
            "body": "All files have been uploaded.",
            "icon": "check",
            "time_str": "Just now",
        }
        card = VitreNotificationCard(notif=notif_data, theme=theme)
        self.assertIn("Transfer Complete", card.lbl_summary.text())
        self.assertIn("Test App", card.lbl_top.text())

        # Test dismiss signal
        dismissed_id = []
        card.dismissed.connect(lambda nid: dismissed_id.append(nid))
        card.btn_close.click()
        self.assertEqual(dismissed_id, [101])

        # Test legacy subclass compatibility
        legacy_card = NotificationCard(notif=notif_data, theme=theme)
        self.assertIsInstance(legacy_card, VitreNotificationCard)

    def test_vitre_notification_card_progress(self):
        """Test file progress notification updates (copy/download)."""
        prog_data = {
            "id": 102,
            "app_name": "Files",
            "summary": "Copying items",
            "is_progress": True,
            "percent": 35,
            "current_file": "document.pdf",
            "eta_str": "12s remaining",
            "speed_str": "14 MB/s",
        }
        card = VitreNotificationCard(notif=prog_data, theme=theme)
        self.assertTrue(hasattr(card, "progress_bar"))
        self.assertEqual(card.progress_bar.value(), 35)
        self.assertIn("35%", card.lbl_percent.text())

        # Update progress dynamically
        prog_data["percent"] = 70
        prog_data["current_file"] = "archive.tar.gz"
        card.update_progress(prog_data)
        self.assertEqual(card.progress_bar.value(), 70)
        self.assertIn("70%", card.lbl_percent.text())

    def test_vitre_notification_item(self):
        """Test notification center drawer item card."""
        item_data = {
            "summary": "Wi-Fi Connected",
            "body": "Connected to ArtanSecure",
            "icon": "wifi",
            "time_str": "1m ago",
        }
        # Test title and body (supporting localization)
        from src.vitre_shell.core.i18n import _
        item = VitreNotificationItem(notif=item_data, theme=theme)
        self.assertEqual(item.lbl_title.text(), _("Wi-Fi Connected"))
        self.assertIn("Connected to ArtanSecure", item.lbl_body.text())

        # Test dismiss signal
        dismissed_called = []
        item.dismissed.connect(lambda: dismissed_called.append(True))
        item.btn_close.click()
        self.assertEqual(dismissed_called, [True])

        # Test legacy subclass compatibility
        legacy_item = NotifCardItem(notif=item_data, theme=theme)
        self.assertIsInstance(legacy_item, VitreNotificationItem)

    def test_vitre_notification_stack(self):
        """Test desktop notification stack manager."""
        stack = VitreNotificationStack(theme=theme)
        self.assertEqual(len(stack.cards), 0)

        notif1 = {"id": 1, "summary": "Alert 1", "body": "Body 1"}
        notif2 = {"id": 2, "summary": "Alert 2", "body": "Body 2"}

        stack.add(notif1)
        stack.add(notif2)
        self.assertEqual(len(stack.cards), 2)
        self.assertIn(1, stack.cards)
        self.assertIn(2, stack.cards)

        # Remove single notification
        stack.remove(1)
        self.assertEqual(len(stack.cards), 1)
        self.assertNotIn(1, stack.cards)

        # Clear all
        stack.clear()
        self.assertEqual(len(stack.cards), 0)

        # Legacy subclass compatibility
        legacy_stack = NotificationStack(theme=theme)
        self.assertIsInstance(legacy_stack, VitreNotificationStack)

    def test_stack_respects_max_visible(self):
        from unittest.mock import patch
        from src.vitre_shell.core.config import config

        stack = VitreNotificationStack(theme=theme)
        with patch.object(
            config, "get",
            side_effect=lambda key, default=None: 2 if key == "notifications.maxVisible" else default,
        ):
            stack.add({"id": 1, "summary": "A", "body": ""})
            stack.add({"id": 2, "summary": "B", "body": ""})
            stack.add({"id": 3, "summary": "C", "body": ""})
        self.assertEqual(len(stack.cards), 2)
        self.assertNotIn(1, stack.cards)
        stack.clear()

    def test_notification_click_open_target(self):
        import tempfile
        from unittest.mock import patch
        from src.vitre_ui.dialogs.notification import open_notification_target
        from src.vitre_shell.core.event_bus import bus

        with tempfile.NamedTemporaryFile() as f:
            with patch(
                "src.vitre_ui.dialogs.notification.QDesktopServices.openUrl",
                return_value=True,
            ) as open_url:
                self.assertTrue(open_notification_target({"file_path": f.name}))
                open_url.assert_called_once()

        opened = []
        callback = opened.append
        bus.subscribe("open_app_requested", callback)
        try:
            self.assertTrue(open_notification_target({"app_id": "firefox"}))
        finally:
            bus.unsubscribe("open_app_requested", callback)
        self.assertEqual(opened, ["firefox"])

    def test_notification_theme_transitions(self):
        """
        Verify that transitioning between dark and light themes dynamically updates
        the title colors of NotificationCenterFlyout, VitreNotificationCard, and VitreNotificationItem.
        In light mode, titles must NEVER be white (#ffffff); in dark mode, they must never be dark (#0f172a / #111111).
        """
        from src.vitre_ui.core.theme import VitreTheme, ThemeMode
        from src.vitre_shell.core.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.components.notification_center import NotificationCenterFlyout

        # 1. Start in Dark mode
        VitreTheme.set_mode(ThemeMode.DARK, sync_config=False)
        dark_cfg = config.copy() if hasattr(config, "copy") else {}
        dark_theme = Theme(config)
        dark_theme.mode = "dark"
        dark_theme._load_mode_tokens()

        flyout = NotificationCenterFlyout(bridge=None, theme=dark_theme)
        card_data = {"id": 201, "summary": "Panel Mode Changed", "body": "Bottom layout applied"}
        card = VitreNotificationCard(notif=card_data, theme=dark_theme)
        item = VitreNotificationItem(notif=card_data, theme=dark_theme)

        # Check dark mode title colors (must NOT be dark #0f172a or #111111)
        self.assertNotIn("color: #0f172a", flyout.lbl_title.styleSheet().lower())
        self.assertNotIn("color: #0f172a", card.lbl_summary.styleSheet().lower())
        self.assertNotIn("color: #0f172a", item.lbl_title.styleSheet().lower())

        # 2. Switch to Light mode
        VitreTheme.set_mode(ThemeMode.LIGHT, sync_config=False)
        light_theme = Theme(config)
        light_theme.mode = "light"
        light_theme._load_mode_tokens()

        flyout.update_theme(light_theme)
        card.update_theme(light_theme)
        item.update_theme(light_theme)

        # In light mode: Title colors MUST be dark text, NEVER white (#ffffff)
        self.assertNotIn("color: #ffffff", flyout.lbl_title.styleSheet().lower())
        self.assertNotIn("color: #ffffff", card.lbl_summary.styleSheet().lower())
        self.assertNotIn("color: #ffffff", item.lbl_title.styleSheet().lower())

        # 3. Switch back to Dark mode
        VitreTheme.set_mode(ThemeMode.DARK, sync_config=False)
        dark_theme._load_mode_tokens()

        flyout.update_theme(dark_theme)
        card.update_theme(dark_theme)
        item.update_theme(dark_theme)

        # Must not be dark anymore
        self.assertNotIn("color: #0f172a", flyout.lbl_title.styleSheet().lower())
        self.assertNotIn("color: #0f172a", card.lbl_summary.styleSheet().lower())
        self.assertNotIn("color: #0f172a", item.lbl_title.styleSheet().lower())


if __name__ == "__main__":
    unittest.main()
