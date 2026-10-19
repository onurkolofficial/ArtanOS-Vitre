"""
Vitre Desktop Environment - Notification Service
Maintains active notification queue, history, and provides org.freedesktop.Notifications integration.
"""

import time
import logging
from typing import List, Dict, Any, Optional
from ..core.event_bus import bus
from src.vitre_shell.core.i18n import _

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

    def _is_app_allowed(self, app_name: str, extra: Dict[str, Any]) -> bool:
        try:
            from ..core.config import config
            # 1. Check global notification setting
            if not config.get("notifications.enabled", True):
                return False

            apps_cfg = config.get("notifications.apps", {})
            candidates = []
            if extra.get("app_id"):
                aid = str(extra["app_id"]).replace(".desktop", "").strip().lower()
                candidates.extend([aid, aid.replace("-", ""), aid.replace("_", "")])

            if app_name:
                name = str(app_name).replace(".desktop", "").strip().lower()
                candidates.extend([
                    name,
                    name.replace(" ", "-"),
                    name.replace(" ", "_"),
                    name.replace(" ", ""),
                    f"vitre-{name}",
                    f"vitre-{name.replace(' ', '-')}"
                ])
                if "mail" in name:
                    candidates.extend(["vitre-mail", "mail"])
                if "terminal" in name:
                    candidates.extend(["vitre-terminal", "terminal"])
                if "file" in name or "dosya" in name:
                    candidates.extend(["vitre-files", "files"])
                if "setting" in name or "ayar" in name:
                    candidates.extend(["vitre-settings", "settings"])
                if "recorder" in name or "kayıt" in name or "screen" in name:
                    candidates.extend(["vitre-screcorder", "screcorder"])

            for c in candidates:
                if c in apps_cfg:
                    return bool(apps_cfg[c])
                perm_val = config.get(f"permissions.apps.{c}.notifications", None)
                if perm_val is not None:
                    return bool(perm_val)
        except Exception:
            pass
        return True

    def notify(self, app_name: str, summary: str, body: str = "", icon: str = "", timeout_ms: int = 10000, urgency: int = 1, **extra) -> int:
        nid = self._next_id
        self._next_id += 1

        notif = {
            "id": nid,
            "app_name": app_name or _("System"),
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

        is_allowed = self._is_app_allowed(app_name, extra)
        if (not self._dnd_enabled or urgency == 2) and (is_allowed or urgency == 2):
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
