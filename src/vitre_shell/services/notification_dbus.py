# -*- coding: utf-8 -*-
"""
Vitre Shell - org.freedesktop.Notifications D-Bus service.

Makes the Vitre notification stack the desktop notification daemon, so
libnotify/notify-send, Firefox, Chrome, Electron, GTK and Qt applications all
land in the same queue/history/DND/permission pipeline as native apps.

dbus-python is used instead of QtDBus because the Notifications spec requires
exact signatures (uint32 return, four-string GetServerInformation, a{sv}
hints, as actions) which Qt's adaptor API cannot express for multi-value
returns.
"""

import logging
import threading
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject

logger = logging.getLogger("ArtanOS.Notifications.DBus")

DBUS_IFACE = "org.freedesktop.Notifications"
DBUS_PATH = "/org/freedesktop/Notifications"

try:
    import dbus
    import dbus.service
    import dbus.mainloop.glib
    from gi.repository import GLib
    _HAS_DBUS_PYTHON = True
except Exception:  # pragma: no cover - depends on optional system packages
    dbus = None
    GLib = None
    _HAS_DBUS_PYTHON = False


def _normalize_actions(actions: Any) -> List[str]:
    if not actions:
        return []
    try:
        return [str(item) for item in actions]
    except Exception:
        return []


if _HAS_DBUS_PYTHON:

    class _NotificationsObject(dbus.service.Object):
        def __init__(self, bus, owner: "NotificationDBusService"):
            super().__init__(bus, DBUS_PATH)
            self.owner = owner

        @dbus.service.method(
            DBUS_IFACE, in_signature="susssasa{sv}i", out_signature="u"
        )
        def Notify(self, app_name, replaces_id, app_icon, summary, body,
                   actions, hints, expire_timeout):
            hints = dict(hints or {})
            desktop_entry = str(
                hints.get("desktop-entry")
                or hints.get("desktop_entry")
                or ""
            ).strip()
            app_name = str(app_name or desktop_entry or "Application")
            summary = str(summary or "")
            body = str(body or "")

            urgency_raw = hints.get("urgency", 1)
            urgency_map = {"low": 0, "normal": 1, "critical": 2}
            try:
                urgency = int(urgency_raw)
            except (TypeError, ValueError):
                urgency = urgency_map.get(str(urgency_raw).lower(), 1)

            icon = str(
                app_icon
                or hints.get("image-path")
                or hints.get("image_path")
                or "preferences-system-notifications"
            )
            if icon.startswith("/") or icon.startswith("file://"):
                icon = "preferences-system-notifications"

            try:
                timeout = int(expire_timeout)
            except (TypeError, ValueError):
                timeout = -1
            if timeout <= 0:
                try:
                    from src.vitre_shell.core.config import config
                    timeout = int(config.get("notifications.timeoutMs", 5000) or 5000)
                except Exception:
                    timeout = 5000

            action_list = _normalize_actions(actions)
            mail_id = str(
                hints.get("x-vitre-mail-id") or hints.get("mail-id") or ""
            )
            suppress_sound = bool(hints.get("suppress-sound", False))

            nid = self.owner.service.notify(
                app_name=app_name,
                summary=summary,
                body=body,
                icon=icon,
                timeout_ms=timeout,
                urgency=urgency,
                replaces_id=int(replaces_id or 0),
                app_id=desktop_entry,
                desktop_entry=desktop_entry,
                actions=action_list,
                default_action="default" if "default" in action_list else "",
                mail_id=mail_id,
                sound=not suppress_sound,
                category=str(hints.get("category") or ""),
            )
            return dbus.UInt32(int(nid))

        @dbus.service.method(DBUS_IFACE, in_signature="u", out_signature="")
        def CloseNotification(self, notification_id):
            self.owner.service.dismiss(int(notification_id), reason=3)

        @dbus.service.method(DBUS_IFACE, in_signature="", out_signature="as")
        def GetCapabilities(self):
            return ["body", "body-markup", "actions", "persistence", "icon-static"]

        @dbus.service.method(DBUS_IFACE, in_signature="", out_signature="ssss")
        def GetServerInformation(self):
            return ("Vitre", "ArtanOS", "1.0", "1.2")

        @dbus.service.signal(DBUS_IFACE, signature="us")
        def ActionInvoked(self, notification_id, action_key):
            pass

        @dbus.service.signal(DBUS_IFACE, signature="uu")
        def NotificationClosed(self, notification_id, reason):
            pass
else:
    _NotificationsObject = None


class NotificationDBusService(QObject):
    """Registers org.freedesktop.Notifications on the session bus."""

    def __init__(self, service, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.service = service
        self._object = None
        self._bus = None
        self._bus_name = None
        self._loop = None
        self._thread = None
        self._started = False
        self._subscribed = False

    @property
    def is_running(self) -> bool:
        return self._started

    def start(self) -> bool:
        if self._started:
            return True
        if not _HAS_DBUS_PYTHON:
            logger.info(
                "dbus-python/python3-gi not available; "
                "org.freedesktop.Notifications disabled"
            )
            return False

        try:
            dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
            bus = dbus.SessionBus()
            # Do not fight an existing daemon (GNOME Shell, dunst, ...).
            self._bus_name = dbus.service.BusName(
                DBUS_IFACE, bus, do_not_queue=True
            )
            self._bus = bus
            self._object = _NotificationsObject(bus, self)
            self._loop = GLib.MainLoop()
            self._thread = threading.Thread(
                target=self._loop.run,
                daemon=True,
                name="vitre-notifications-dbus",
            )
            self._thread.start()
            self._started = True
            self._wire_bus()
            logger.info("org.freedesktop.Notifications D-Bus service registered")
            return True
        except Exception as exc:
            logger.warning(
                "Could not register org.freedesktop.Notifications: %s", exc
            )
            self._object = None
            self._bus = None
            self._bus_name = None
            return False

    def _wire_bus(self):
        if self._subscribed:
            return
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("notification_action_invoked", self._on_action_invoked)
            bus.subscribe("notification_closed", self._on_notification_closed)
            self._subscribed = True
        except Exception:
            pass

    def _idle_emit(self, fn, *args):
        """Runs a D-Bus signal method on the GLib loop thread."""
        if GLib is None:
            return
        try:
            GLib.idle_add(lambda: (fn(*args), False)[1])
        except Exception:
            pass

    def _on_action_invoked(self, data):
        if not self._object or not isinstance(data, dict):
            return
        try:
            nid = int(data.get("id"))
            action = str(data.get("action") or "default")
            self._idle_emit(self._object.ActionInvoked, nid, action)
        except Exception:
            pass

    def _on_notification_closed(self, data):
        if not self._object or not isinstance(data, dict):
            return
        try:
            nid = int(data.get("id"))
            reason = int(data.get("reason") or 2)
            self._idle_emit(self._object.NotificationClosed, nid, reason)
        except Exception:
            pass

    def stop(self):
        if self._loop is not None:
            try:
                GLib.idle_add(self._loop.quit)
            except Exception:
                pass
        self._started = False


__all__ = ["NotificationDBusService", "DBUS_IFACE", "DBUS_PATH"]
