"""
Vitre Desktop Environment - Notification Service
Maintains active notification queue, history, and provides org.freedesktop.Notifications integration.
"""

import time
import logging
from typing import List, Dict, Any, Optional
from ..core.event_bus import bus

logger = logging.getLogger("Artan Linux.Notifications")


class NotificationService:
    def __init__(self):
        self._next_id = 1
        self._active_notifications: List[Dict[str, Any]] = []
        self._history: List[Dict[str, Any]] = []
        self._dnd_enabled = False  # Do Not Disturb

    @property
    def active_notifications(self) -> List[Dict[str, Any]]:
        return self._active_notifications

    @property
    def history(self) -> List[Dict[str, Any]]:
        return self._history

    @property
    def dnd_enabled(self) -> bool:
        return self._dnd_enabled

    def toggle_dnd(self) -> None:
        self._dnd_enabled = not self._dnd_enabled
        bus.emit("notifications_changed", {
            "active": self._active_notifications,
            "count": len(self._history),
            "dnd": self._dnd_enabled
        })

    def notify(self, app_name: str, summary: str, body: str = "", icon: str = "", timeout_ms: int = 10000, urgency: int = 1, **extra) -> int:
        nid = self._next_id
        self._next_id += 1

        notif = {
            "id": nid,
            "app_name": app_name or "Sistem",
            "summary": summary,
            "body": body,
            "icon": icon or "preferences-system-notifications",
            "timestamp": time.time(),
            "time_str": time.strftime("%H:%M"),
            "urgency": urgency,  # 0: Low, 1: Normal, 2: Critical
            "timeout_ms": timeout_ms,
            **extra
        }

        self._history.insert(0, notif)
        if len(self._history) > 100:
            self._history.pop()

        if not self._dnd_enabled or urgency == 2:
            self._active_notifications.append(notif)
            bus.emit("notification_popup", notif)

        bus.emit("notifications_changed", {
            "active": self._active_notifications,
            "count": len(self._history),
            "dnd": self._dnd_enabled
        })
        return nid

    def dismiss(self, nid: int) -> None:
        self._active_notifications = [n for n in self._active_notifications if n["id"] != nid]
        bus.emit("notifications_changed", {
            "active": self._active_notifications,
            "count": len(self._history),
            "dnd": self._dnd_enabled
        })

    def clear_all(self) -> None:
        self._active_notifications.clear()
        self._history.clear()
        bus.emit("notifications_changed", {
            "active": [],
            "count": 0,
            "dnd": self._dnd_enabled
        })


notification_service = NotificationService()
