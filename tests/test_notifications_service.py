# -*- coding: utf-8 -*-
"""
NotificationService tests:
- general desktop-entry/app-id permission matching
- DND + critical urgency behavior
- progress update / dismiss propagation
- IPC payload dispatch (notify / progress / dismiss)
"""

import unittest
from unittest.mock import patch

from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.core.config import config
from src.vitre_shell.services.notifications import NotificationService


class TestNotificationService(unittest.TestCase):
    def setUp(self):
        self.service = NotificationService()
        self._popups = []
        self._dismisses = []
        self._progress = []
        bus.subscribe("notification_popup", self._popups.append)
        bus.subscribe("notification_dismiss", self._dismisses.append)
        bus.subscribe("notification_progress_update", self._progress.append)

    def tearDown(self):
        bus.unsubscribe("notification_popup", self._popups.append)
        bus.unsubscribe("notification_dismiss", self._dismisses.append)
        bus.unsubscribe("notification_progress_update", self._progress.append)

    def test_desktop_entry_permission_matching(self):
        def fake_get(key, default=None):
            if key == "notifications.enabled":
                return True
            if key == "notifications.apps":
                return {"firefox": False}
            return default

        with patch.object(config, "get", side_effect=fake_get):
            self.assertFalse(
                self.service._is_app_allowed("Firefox", {"desktop_entry": "firefox"})
            )
            self.assertFalse(
                self.service._is_app_allowed(
                    "Firefox", {"app_id": "firefox.desktop"}
                )
            )
            self.assertTrue(
                self.service._is_app_allowed("Other", {"desktop_entry": "other"})
            )

    def test_dnd_and_critical_urgency(self):
        self.service._dnd_enabled = False
        normal_id = self.service.notify("App", "Normal", "body", urgency=1)
        self.assertTrue(any(n["id"] == normal_id for n in self._popups))

        self.service._dnd_enabled = True
        before = len(self._popups)
        self.service.notify("App", "Suppressed", "body", urgency=1)
        self.assertEqual(len(self._popups), before)

        critical_id = self.service.notify("App", "Critical", "body", urgency=2)
        self.assertTrue(any(n["id"] == critical_id for n in self._popups))
        self.assertTrue(any(n["id"] == critical_id for n in self.service.active_notifications))

    def test_progress_and_dismiss_propagation(self):
        nid = self.service.notify(
            "App", "Copying", "file.bin", is_progress=True, percent=0, id=4242
        )
        self.assertEqual(nid, 4242)

        self.service.update_progress({"id": 4242, "percent": 55})
        self.assertEqual(self._progress[-1]["percent"], 55)

        self.service.dismiss(4242)
        self.assertFalse(
            any(n["id"] == 4242 for n in self.service.active_notifications)
        )
        self.assertTrue(any(d.get("id") == 4242 for d in self._dismisses))

    def test_ipc_dispatch(self):
        self.service._handle_ipc_notification({
            "type": "notify",
            "app_name": "IPC App",
            "summary": "Hello",
            "body": "World",
            "mail_id": "mail-1",
            "app_id": "ipc.app",
        })
        self.assertTrue(any(n["id"] == self._popups[-1]["id"] for n in self._popups))
        self.assertEqual(self._popups[-1]["mail_id"], "mail-1")

        self.service._handle_ipc_notification({
            "type": "progress_update",
            "id": self._popups[-1]["id"],
            "percent": 70,
        })
        self.assertEqual(self._progress[-1]["percent"], 70)

        self.service._handle_ipc_notification({
            "type": "dismiss",
            "id": self._popups[-1]["id"],
        })
        self.assertTrue(any(d.get("id") == self._popups[-1]["id"] for d in self._dismisses))


    def test_battery_and_airplane_events(self):
        from src.vitre_shell.services.event_notifications import event_notifications

        notes = []
        with patch.object(
            event_notifications, "_notify",
            side_effect=lambda **kw: notes.append(kw),
        ):
            event_notifications._last_charging = True
            event_notifications._last_battery_alert = 0
            event_notifications._on_battery_changed(
                {"percentage": 10, "charging": False}
            )
            self.assertTrue(any("Battery" in n.get("summary", "") for n in notes))

            notes.clear()
            event_notifications._last_airplane = False
            event_notifications._on_network_changed(
                {"airplane_mode": True, "wifi_enabled": False,
                 "connected": False, "type": None, "ssid": ""}
            )
            self.assertTrue(any("Airplane" in n.get("summary", "") for n in notes))


if __name__ == "__main__":
    unittest.main()
