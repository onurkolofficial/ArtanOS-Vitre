"""
Vitre Desktop Environment - Notification Service
Maintains active notification queue, history, and provides org.freedesktop.Notifications integration.
"""

import os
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

logger = logging.getLogger("Artan Linux.Notifications")


class NotificationService:
    def __init__(self):
        self._next_id = 1
        self._active_notifications: List[Dict[str, Any]] = []
        self._history: List[Dict[str, Any]] = []
        self._dnd_enabled = False  # Do Not Disturb
        self._listener_socket = None
        self._listener_thread = None
        self._start_socket_listener()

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

    def _start_socket_listener(self):
        """Start a Unix socket listener for cross-process desktop notifications."""
        if os.name == "nt":
            return
        try:
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            sock_path = os.path.join(runtime, "vitre-notifications.sock")
            if os.path.exists(sock_path):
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
        except Exception as e:
            logger.debug(f"Notification socket server not started: {e}")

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
                    QTimer.singleShot(0, lambda d=data: self._handle_ipc_notification(d))
            except socket.timeout:
                continue
            except Exception:
                pass

    def _handle_ipc_notification(self, data: dict):
        if not isinstance(data, dict):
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

        self.notify(
            app_name=app_name,
            summary=summary,
            body=body,
            icon=icon,
            timeout_ms=timeout_ms,
            urgency=urgency,
            file_path=file_path,
        )


notification_service = NotificationService()


def send_ipc_notification(
    app_name: str,
    summary: str,
    body: str = "",
    icon: str = "camera",
    file_path: Optional[Path] = None,
    timeout_ms: int = 5000,
    urgency: int = 1,
    copy_clipboard: bool = False,
) -> bool:
    """Dispatches a notification over IPC socket to Vitre Shell, with fallbacks."""
    payload = {
        "app_name": app_name,
        "summary": summary,
        "body": body,
        "icon": icon,
        "timeout_ms": timeout_ms,
        "urgency": urgency,
        "file_path": str(file_path) if file_path else None,
        "copy_clipboard": copy_clipboard,
    }
    raw = json.dumps(payload) + "\n"

    # 1. Vitre Shell IPC notification socket
    runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    for candidate in [
        os.path.join(runtime, "vitre-notifications.sock"),
        "/tmp/vitre-notifications.sock",
    ]:
        if os.path.exists(candidate):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.settimeout(0.35)
                s.connect(candidate)
                s.sendall(raw.encode("utf-8"))
                s.close()
                return True
            except Exception:
                pass

    # 2. Local in-process notification_service
    try:
        notification_service.notify(
            app_name=app_name,
            summary=summary,
            body=body,
            icon=icon,
            timeout_ms=timeout_ms,
            urgency=urgency,
            file_path=str(file_path) if file_path else None,
        )
    except Exception:
        pass

    # 3. Standard Linux notify-send fallback
    import shutil
    import subprocess
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(["notify-send", "-a", app_name, "-i", icon, summary, body])
            return True
        except Exception:
            pass

    return False
