# -*- coding: utf-8 -*-
"""
Vitre Shell - Mail Tray Service
In-process background mail polling, unread count tracking, and desktop notifications.
Reuses vitre_mail backend but runs inside shell process for zero extra process overhead,
matching the architecture of GpuTrayService.
"""

import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
from PySide6.QtCore import QObject, QTimer, Signal

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.i18n import _

try:
    from src.vitre_mail.storage import MailStorage
    from src.vitre_mail.models import MailMessage
    HAS_MAIL_BACKEND = True
except Exception:
    HAS_MAIL_BACKEND = False
    MailStorage = None
    MailMessage = None


class MailTrayService(QObject):
    """
    In-process background service for Vitre Mail:
    - Periodically checks for new emails and unread count
    - Emits mail_tray_updated for panel MailPill and SystemTrayFlyout
    - Emits desktop notifications when new mail arrives (with subject and preview)
    - Responds to notification clicks and manual checks
    """
    mail_updated = Signal(dict)
    mail_notification_clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.storage: Optional[MailStorage] = None
        self._timer: Optional[QTimer] = None
        self._available = False
        self._unread_count = 0
        self._last_status: Dict[str, Any] = {"unread": 0, "tooltip": _("Vitre Mail"), "accounts_count": 0}
        self._last_notified_mail_id: Optional[str] = None

        if HAS_MAIL_BACKEND and MailStorage is not None:
            try:
                self.storage = MailStorage()
                self._available = True
            except Exception:
                self.storage = None
                self._available = False

        # Wire bus listener for opening mail or triggering manual check
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("mail_notification_open", self._on_bus_open_mail)
            bus.on("check_mail_requested", lambda *a: self.check_new_mail())
        except Exception:
            pass

    def start(self, interval_ms: int = 45000) -> bool:
        """Starts background mail polling (default: every 45s)."""
        if not self._available or self.storage is None:
            return False

        # Check if user has explicitly disabled vitre-mail in autostart
        try:
            from src.vitre_sysman.core.autostart import is_enabled
            if not is_enabled("vitre-mail.desktop"):
                return False
        except Exception:
            pass

        if self._timer is not None and self._timer.isActive():
            self.refresh_status()
            return True

        self._timer = QTimer(self)
        self._timer.setInterval(max(5000, int(interval_ms)))
        self._timer.timeout.connect(self.check_new_mail)
        self._timer.start()

        # Immediate initial status calculation
        self.refresh_status()
        return True

    def stop(self):
        """Stops background polling."""
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
            self._timer = None

    def refresh_status(self) -> Dict[str, Any]:
        """Calculates current unread counts and emits status to panel and tray."""
        if not self.storage:
            return self._last_status

        try:
            counts = self.storage.get_unread_counts()
            unread_total = counts.get("total", 0)
            self._unread_count = unread_total
            accounts = self.storage.get_accounts()

            if unread_total > 0:
                tip = f"{_('Vitre Mail')} — {unread_total} {_('unread message')}"
            else:
                tip = f"{_('Vitre Mail')} — {_('All messages read')}"

            status = {
                "unread": unread_total,
                "accounts_count": len(accounts),
                "tooltip": tip
            }
            self._last_status = status
            self.mail_updated.emit(status)

            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("mail_tray_updated", status)
            except Exception:
                pass

            return status
        except Exception:
            return self._last_status

    def check_new_mail(self):
        """Checks for new incoming messages from backend storage and notifies."""
        if not self.storage:
            return

        try:
            new_messages = self.storage.check_for_new_messages()
            if new_messages:
                for msg in new_messages:
                    self.notify_new_mail(msg)

            self.refresh_status()
        except Exception:
            pass

    def notify_new_mail(self, mail):
        """Dispatches native desktop notification when a new email arrives."""
        try:
            self._last_notified_mail_id = mail.id
            summary = mail.subject or _("(No Subject)")
            sender = mail.sender_name or mail.sender_email or _("Unknown Sender")
            snippet = mail.snippet or (mail.body_text[:90] if mail.body_text else "")
            body = f"{sender}: {snippet}" if snippet else sender

            from src.vitre_shell.services.notifications import notification_service
            notification_service.notify(
                app_name=_("Vitre Mail"),
                summary=summary,
                body=body,
                icon="mail",
                timeout_ms=10000,
                urgency=1
            )
            # Emit desktop sound
            try:
                from src.vitre_shell.services.audio import audio_service
                audio_service.play_sound("notification")
            except Exception:
                pass
        except Exception:
            pass

    def _on_bus_open_mail(self, mail_id=None):
        """Opens vitre-mail embedded or standalone when a notification is clicked."""
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("open_app_requested", "vitre-mail")
        except Exception:
            pass

    def get_status(self) -> Dict[str, Any]:
        return self._last_status

    def is_available(self) -> bool:
        return bool(self._available)


_mail_tray_service: Optional[MailTrayService] = None

def get_mail_tray_service(parent=None) -> MailTrayService:
    global _mail_tray_service
    if _mail_tray_service is None:
        _mail_tray_service = MailTrayService(parent=parent)
    elif parent is not None and _mail_tray_service.parent() is None:
        try:
            _mail_tray_service.setParent(parent)
        except Exception:
            pass
    return _mail_tray_service
