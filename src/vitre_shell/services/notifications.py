"""
Vitre Desktop Environment - Notification Service
Maintains active notification queue, history, and provides org.freedesktop.Notifications integration.
"""

import os
import queue
import time
import socket
import threading
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtCore import QTimer
from ..core.event_bus import bus
from src.vitre_shell.core.i18n import _

logger = logging.getLogger("ArtanOS.Notifications")


class NotificationService:
    def __init__(self, start_ipc: bool = False):
        self._next_id = 1
        self._active_notifications: List[Dict[str, Any]] = []
        self._history: List[Dict[str, Any]] = []
        self._dnd_enabled = False  # Do Not Disturb
        self._listener_socket = None
        self._listener_thread = None
        self._ipc_started = False
        self._ipc_queue = queue.Queue()
        self._ipc_poll_timer = None
        self._id_lock = threading.Lock()
        # Only the shell owns the IPC socket. Toplevel apps merely connect to
        # it; starting a listener in every process would unlink the shell's
        # socket and silently swallow their notifications.
        if start_ipc:
            self.start_ipc_server()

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

    @staticmethod
    def _app_key_candidates(*values: Any) -> List[str]:
        """Normalizes app names/desktop ids into comparable permission keys."""
        candidates: List[str] = []
        for raw in values:
            if not raw:
                continue
            value = str(raw).strip().lower()
            if value.endswith(".desktop"):
                value = value[:-8]
            # org.gnome.Nautilus and org.gnome.Nautilus.desktop are common.
            value = value.replace(" ", "-")
            variants = {
                value,
                value.replace("-", ""),
                value.replace("_", ""),
                value.replace("-", "_"),
                value.split("/")[-1],
                value.split(".")[-1],
            }
            for v in list(variants):
                if v.startswith("vitre-"):
                    variants.add(v[6:])
                else:
                    variants.add(f"vitre-{v}")
            candidates.extend(v for v in variants if v)
        # Preserve order while removing duplicates.
        seen = set()
        return [c for c in candidates if not (c in seen or seen.add(c))]

    def _is_app_allowed(self, app_name: str, extra: Dict[str, Any]) -> bool:
        try:
            from ..core.config import config
            # 1. Check global notification setting
            if not config.get("notifications.enabled", True):
                return False

            apps_cfg = config.get("notifications.apps", {}) or {}
            candidates = self._app_key_candidates(
                extra.get("app_id"),
                extra.get("desktop_entry"),
                extra.get("desktop_entry_name"),
                extra.get("app_name"),
                app_name,
            )

            for c in candidates:
                if c in apps_cfg:
                    val = apps_cfg[c]
                    if isinstance(val, dict):
                        return bool(val.get("notifications", True))
                    return bool(val)
                perm_val = config.get(f"permissions.apps.{c}.notifications", None)
                if perm_val is not None:
                    return bool(perm_val)

            # Friendly aliases for the built-in Vitre applications.
            name = str(app_name or "").lower()
            aliases = {
                "mail": ["vitre-mail", "mail"],
                "posta": ["vitre-mail", "mail"],
                "terminal": ["vitre-terminal", "terminal"],
                "file": ["vitre-files", "files"],
                "dosya": ["vitre-files", "files"],
                "setting": ["vitre-settings", "settings"],
                "ayar": ["vitre-settings", "settings"],
                "recorder": ["vitre-screcorder", "screcorder"],
                "kayıt": ["vitre-screcorder", "screcorder"],
                "clock": ["vitre-clock", "clock", "saat"],
                "saat": ["vitre-clock", "clock"],
            }
            for needle, keys in aliases.items():
                if needle in name:
                    for key in keys:
                        if key in apps_cfg:
                            return bool(apps_cfg[key])
                        perm_val = config.get(f"permissions.apps.{key}.notifications", None)
                        if perm_val is not None:
                            return bool(perm_val)
        except Exception:
            pass
        return True

    def notify(self, app_name: str, summary: str, body: str = "", icon: str = "", timeout_ms: int = 10000, urgency: int = 1, **extra) -> int:
        replaces_id = 0
        try:
            replaces_id = int(extra.pop("replaces_id", 0) or 0)
        except (TypeError, ValueError):
            replaces_id = 0

        existing = None
        if replaces_id:
            existing = next(
                (n for n in self._active_notifications if n.get("id") == replaces_id),
                None,
            )

        if existing is not None:
            nid = replaces_id
        else:
            with self._id_lock:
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

        if existing is not None:
            existing.update(notif)
            notif = existing
        else:
            self._history.insert(0, notif)
            if len(self._history) > 100:
                self._history.pop()

        is_allowed = self._is_app_allowed(app_name, extra)
        if (not self._dnd_enabled or urgency == 2) and (is_allowed or urgency == 2):
            if existing is None:
                self._active_notifications.append(notif)
            # Re-emitting for replaces_id lets the toast update in place.
            bus.emit("notification_popup", notif)

        bus.emit("notifications_changed", {
            "active": self._active_notifications,
            "count": len(self._history),
            "dnd": self._dnd_enabled
        })
        return int(notif.get("id", nid))

    def update_progress(self, data: Dict[str, Any]) -> None:
        """Updates an existing progress notification and asks the UI to refresh."""
        try:
            nid = int(data.get("id"))
        except (TypeError, ValueError):
            return
        for collection in (self._active_notifications, self._history):
            for notif in collection:
                if notif.get("id") == nid:
                    notif.update(data)
        bus.emit("notification_progress_update", data)

    def dismiss(self, nid: int, reason: int = 2, notify_ui: bool = True) -> None:
        try:
            nid = int(nid)
        except (TypeError, ValueError):
            return
        before = len(self._active_notifications)
        self._active_notifications = [
            n for n in self._active_notifications if n.get("id") != nid
        ]
        if notify_ui:
            bus.emit("notification_dismiss", {"id": nid, "reason": reason})
        if len(self._active_notifications) != before or reason != 2:
            bus.emit("notification_closed", {"id": nid, "reason": reason})
        bus.emit("notifications_changed", {
            "active": self._active_notifications,
            "count": len(self._history),
            "dnd": self._dnd_enabled
        })

    def clear_all(self) -> None:
        ids = [n.get("id") for n in self._active_notifications if n.get("id") is not None]
        self._active_notifications.clear()
        self._history.clear()
        for nid in ids:
            bus.emit("notification_dismiss", {"id": nid, "reason": 3})
            bus.emit("notification_closed", {"id": nid, "reason": 3})
        bus.emit("notifications_changed", {
            "active": [],
            "count": 0,
            "dnd": self._dnd_enabled
        })

    def start_ipc_server(self) -> bool:
        """Starts the shell-owned Unix socket listener.

        Must only be called by the long-running shell process. Calling it from
        a toplevel app used to unlink the shell's live socket and route every
        notification into the app itself.
        """
        if os.name == "nt":
            return False
        try:
            from PySide6.QtWidgets import QApplication
            if QApplication.instance() is None:
                # The poll timer needs the Qt event loop.
                return False
        except Exception:
            pass
        if self._ipc_started and self._listener_socket is not None:
            return True
        return self._start_socket_listener()

    def _start_socket_listener(self) -> bool:
        """Start a Unix socket listener for cross-process desktop notifications."""
        sock_path = os.path.join(
            os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vitre-notifications.sock"
        )
        try:
            # Never steal a live socket from the shell or another daemon.
            if os.path.exists(sock_path):
                probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                probe.settimeout(0.2)
                try:
                    probe.connect(sock_path)
                    probe.close()
                    logger.info("Notification IPC socket already owned by another process")
                    return False
                except Exception:
                    probe.close()
                    try:
                        os.unlink(sock_path)
                    except Exception:
                        pass

            self._listener_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._listener_socket.bind(sock_path)
            self._listener_socket.listen(10)
            self._listener_socket.settimeout(1.0)
            self._listener_thread = threading.Thread(
                target=self._socket_listener_loop, daemon=True
            )
            self._listener_thread.start()

            # Decode IPC messages on the Qt main thread. QTimer.singleShot
            # cannot be used from the socket thread (no Qt event loop there).
            self._ipc_poll_timer = QTimer()
            self._ipc_poll_timer.setInterval(40)
            self._ipc_poll_timer.timeout.connect(self._drain_ipc_queue)
            self._ipc_poll_timer.start()

            self._ipc_started = True
            logger.info("Notification IPC socket listening at %s", sock_path)
            return True
        except Exception as e:
            logger.debug(f"Notification socket server not started: {e}")
            return False

    def _socket_listener_loop(self):
        while getattr(self, "_listener_socket", None):
            try:
                conn, _ = self._listener_socket.accept()
                raw = conn.recv(65536).decode("utf-8").strip()
                try:
                    conn.sendall(b"OK\n")
                except Exception:
                    pass
                conn.close()
                if raw:
                    data = json.loads(raw)
                    self._ipc_queue.put(data)
            except socket.timeout:
                continue
            except Exception:
                pass

    def _drain_ipc_queue(self):
        while True:
            try:
                data = self._ipc_queue.get_nowait()
            except queue.Empty:
                return
            try:
                self._handle_ipc_notification(data)
            except Exception:
                logger.exception("Failed to handle IPC notification")

    def _handle_ipc_notification(self, data: dict):
        if not isinstance(data, dict):
            return

        kind = str(data.get("type") or "notify").strip().lower()
        if kind in ("progress_update", "progress"):
            self.update_progress(data)
            return
        if kind in ("dismiss", "close"):
            try:
                reason = int(data.get("reason", 2) or 2)
            except (TypeError, ValueError):
                reason = 2
            self.dismiss(data.get("id"), reason=reason)
            return
        if kind == "clear":
            self.clear_all()
            return

        app_name = data.get("app_name", _("System"))
        summary = data.get("summary", "")
        body = data.get("body", "")
        icon = data.get("icon", "camera")
        timeout_ms = data.get("timeout_ms", 5000)
        urgency = data.get("urgency", 1)
        file_path = data.get("file_path")
        copy_clipboard = data.get("copy_clipboard", False)

        # Persist screenshot/image in long-running shell clipboard
        if copy_clipboard and file_path:
            p = Path(file_path)
            if p.exists():
                try:
                    from PySide6.QtGui import QPixmap, QClipboard, QImage
                    from PySide6.QtCore import QMimeData, QUrl
                    from PySide6.QtWidgets import QApplication
                    pm = QPixmap(str(p))
                    if not pm.isNull():
                        cb = QApplication.clipboard()
                        if cb:
                            mime = QMimeData()
                            img = pm.toImage()
                            mime.setImageData(img)
                            mime.setUrls([QUrl.fromLocalFile(str(p.resolve()))])
                            mime.setText(str(p.resolve()))
                            cb.setMimeData(mime, QClipboard.Mode.Clipboard)
                            cb.setImage(img, QClipboard.Mode.Clipboard)
                            cb.setPixmap(pm, QClipboard.Mode.Clipboard)
                except Exception as e:
                    logger.debug(f"Shell clipboard sync failed: {e}")

        reserved = {
            "type", "app_name", "summary", "body", "icon", "timeout_ms",
            "urgency", "file_path", "copy_clipboard",
        }
        extra = {k: v for k, v in data.items() if k not in reserved}

        self.notify(
            app_name=app_name,
            summary=summary,
            body=body,
            icon=icon,
            timeout_ms=timeout_ms,
            urgency=urgency,
            file_path=file_path,
            **extra,
        )


notification_service = NotificationService()


def _notification_socket_paths() -> List[str]:
    runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    return [
        os.path.join(runtime, "vitre-notifications.sock"),
        "/tmp/vitre-notifications.sock",
    ]


def is_notification_socket_available() -> bool:
    """True when the shell notification socket accepts connections."""
    if os.name == "nt":
        return False
    for candidate in _notification_socket_paths():
        if not os.path.exists(candidate):
            continue
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        probe.settimeout(0.2)
        try:
            probe.connect(candidate)
            return True
        except Exception:
            pass
        finally:
            try:
                probe.close()
            except Exception:
                pass
    return False


def _send_ipc_payload(payload: Dict[str, Any]) -> bool:
    """Sends one JSON message to the shell's notification socket."""
    if os.name == "nt":
        return False
    raw = json.dumps(payload) + "\n"
    for candidate in _notification_socket_paths():
        if not os.path.exists(candidate):
            continue
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.35)
            s.connect(candidate)
            s.sendall(raw.encode("utf-8"))
            s.close()
            return True
        except Exception:
            try:
                s.close()
            except Exception:
                pass
    return False


def send_ipc_notification(
    app_name: str,
    summary: str,
    body: str = "",
    icon: str = "camera",
    file_path: Optional[Path] = None,
    timeout_ms: int = 5000,
    urgency: int = 1,
    copy_clipboard: bool = False,
    app_id: str = "",
    desktop_entry: str = "",
    actions: Optional[List[str]] = None,
    mail_id: str = "",
    sound: bool = True,
    **extra: Any,
) -> bool:
    """Dispatches a notification over IPC socket to Vitre Shell, with fallbacks."""
    payload: Dict[str, Any] = {
        "type": "notify",
        "app_name": app_name,
        "summary": summary,
        "body": body,
        "icon": icon,
        "timeout_ms": timeout_ms,
        "urgency": urgency,
        "file_path": str(file_path) if file_path else None,
        "copy_clipboard": bool(copy_clipboard),
        "app_id": app_id,
        "desktop_entry": desktop_entry,
        "actions": actions or [],
        "mail_id": mail_id,
        "sound": bool(sound),
    }
    payload.update(extra)

    # 1. Vitre Shell IPC notification socket (handles queue/DND/permissions).
    if _send_ipc_payload(payload):
        return True

    # 2. Standard Linux notify-send fallback. It talks to whatever implements
    #    org.freedesktop.Notifications (the Vitre D-Bus service when running).
    import shutil
    import subprocess
    if shutil.which("notify-send"):
        try:
            args = ["notify-send", "-a", app_name, "-i", icon]
            if urgency >= 2:
                args.append("-u")
                args.append("critical")
            args.extend([summary, body])
            subprocess.Popen(args)
            return True
        except Exception:
            pass

    return False


def send_ipc_progress_update(notification_id: int, data: Dict[str, Any]) -> bool:
    """Updates a progress toast owned by the shell."""
    payload = dict(data or {})
    payload["type"] = "progress_update"
    payload["id"] = notification_id
    return _send_ipc_payload(payload)


def send_ipc_dismiss(notification_id: int, reason: int = 2) -> bool:
    """Closes a notification in the shell (used for cross-process cancel)."""
    return _send_ipc_payload({
        "type": "dismiss",
        "id": notification_id,
        "reason": reason,
    })


def send_ipc_clear() -> bool:
    return _send_ipc_payload({"type": "clear"})
