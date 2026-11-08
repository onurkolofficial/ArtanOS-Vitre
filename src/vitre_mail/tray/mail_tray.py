# -*- coding: utf-8 -*-
"""
vitre-mail - System Tray & Notification Integration
Provides system tray icon, background sync, unread badges, and native desktop notifications.
"""

import sys
import shutil
import subprocess
from typing import Optional, Dict, Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QSystemTrayIcon, QMenu, QApplication, QWidget
)
from PySide6.QtGui import QIcon, QCursor, QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_mail.core.models import MailMessage
from src.vitre_mail.core.storage import MailStorage


class VitreMailTrayIcon(QSystemTrayIcon):
    """
    Native system tray icon for Vitre Mail.
    Allows running in background, minimizes on window close, displays unread count,
    provides quick actions, and dispatches native desktop notifications for new emails.
    """
    mail_notification_clicked = Signal(str)  # Emits mail_id

    def __init__(self, window, storage: MailStorage, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent or window)
        self.window = window
        self.storage = storage
        self.theme = theme
        self._last_notified_mail_id: Optional[str] = None

        # Build icon
        self._update_icon()

        # Build context menu
        self.menu = QMenu()
        self._build_menu()
        self.setContextMenu(self.menu)

        # Signal connections
        self.activated.connect(self._on_tray_activated)
        self.messageClicked.connect(self._on_message_clicked)

        # Sync timer: poll for new messages every 45 seconds
        self.sync_timer = QTimer(self)
        self.sync_timer.setInterval(45000)
        self.sync_timer.timeout.connect(self.check_new_mail)
        self.sync_timer.start()

        # Listen to event bus for notification click events
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("mail_notification_open", self._on_bus_open_mail)
        except Exception:
            pass

        # Update initial status
        self.update_status()

    def _update_icon(self):
        try:
            icon = SvgIconHelper.icon("mail", color="#38bdf8", size=22)
            self.setIcon(icon)
        except Exception:
            pass

    def _build_menu(self):
        self.menu.clear()

        # Apply dark theme styling to tray menu
        card_bg = getattr(self.theme, "surface_solid", "rgba(15, 23, 42, 0.95)") if self.theme else "rgba(15, 23, 42, 0.95)"
        text_col = getattr(self.theme, "text", "#f8fafc") if self.theme else "#f8fafc"
        hover_bg = getattr(self.theme, "hover_bg", "rgba(56, 189, 248, 0.18)") if self.theme else "rgba(56, 189, 248, 0.18)"
        border_col = getattr(self.theme, "border", "rgba(255, 255, 255, 0.12)") if self.theme else "rgba(255, 255, 255, 0.12)"

        self.menu.setStyleSheet(f"""
            QMenu {{
                background-color: #0f172a;
                color: {text_col};
                border: 1px solid {border_col};
                border-radius: 8px;
                padding: 6px;
                font-size: 12.5px;
            }}
            QMenu::item {{
                padding: 6px 24px 6px 10px;
                border-radius: 6px;
            }}
            QMenu::item:selected {{
                background-color: {hover_bg};
                color: #38bdf8;
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {border_col};
                margin: 4px 6px;
            }}
        """)

        # Header item (app title & unread summary)
        self.act_header = self.menu.addAction(SvgIconHelper.icon("mail", "#38bdf8", 14), _("Vitre Mail"))
        self.act_header.setEnabled(False)

        self.menu.addSeparator()

        # Action: Open Window
        act_open = self.menu.addAction(SvgIconHelper.icon("app", "#38bdf8", 14), _("Open"))
        act_open.triggered.connect(self._show_window)

        # Action: Compose
        act_compose = self.menu.addAction(SvgIconHelper.icon("edit", "#38bdf8", 14), _("Compose New Message"))
        act_compose.triggered.connect(self._open_compose)

        # Action: Check Mail
        act_check = self.menu.addAction(SvgIconHelper.icon("refresh", "#38bdf8", 14), _("Check Mail"))
        act_check.triggered.connect(self.check_new_mail)

        self.menu.addSeparator()

        # Action: Quit
        act_quit = self.menu.addAction(SvgIconHelper.icon("window_close", "#ef4444", 14), _("Exit"))
        act_quit.triggered.connect(self._force_quit)

    def update_status(self):
        """Refreshes tray tooltip, unread count badge, and emits status to Vitre shell."""
        try:
            counts = self.storage.get_unread_counts()
            unread_total = counts.get("total", 0)

            if unread_total > 0:
                tip = f"Vitre Mail — {unread_total} " + _("unread message")
                if hasattr(self, "act_header"):
                    self.act_header.setText(f"Vitre Mail ({unread_total} " + _("new") + ")")
            else:
                tip = _("Vitre Mail — All messages read")
                if hasattr(self, "act_header"):
                    self.act_header.setText(_("Vitre Mail"))

            self.setToolTip(tip)

            # Emit status on event bus for Vitre Shell System Tray Flyout
            try:
                from src.vitre_shell.core.event_bus import bus
                accounts = self.storage.get_accounts()
                bus.emit("mail_tray_updated", {
                    "unread": unread_total,
                    "accounts_count": len(accounts),
                    "tooltip": tip
                })
            except Exception:
                pass
        except Exception:
            pass

    def check_new_mail(self):
        """Checks for incoming messages and triggers notifications for new ones."""
        try:
            new_messages = self.storage.check_for_new_messages()
            if new_messages:
                # Update UI
                if hasattr(self.window, "content_widget"):
                    self.window.content_widget.refresh_all()

                # Dispatch notification for each new message (or latest)
                for msg in new_messages:
                    self.notify_new_mail(msg)

            self.update_status()
        except Exception:
            pass

    def notify_new_mail(self, mail: MailMessage):
        """
        Dispatches native desktop notification when a new email arrives.
        Displays the mail subject clearly in the title, with sender and body preview.
        """
        self._last_notified_mail_id = mail.id
        summary = mail.subject or _("(No Subject)")
        sender = mail.sender_name or mail.sender_email or _("Unknown Sender")
        snippet = mail.snippet or (mail.body_text[:90] if mail.body_text else "")
        body = f"{sender}: {snippet}" if snippet else sender
        icon_name = "mail"

        notified = False

        # 1. Native Vitre Shell Notification Service
        try:
            from src.vitre_shell.services.notifications import notification_service
            notification_service.notify(
                app_name=_("Vitre Mail"),
                summary=summary,
                body=body,
                icon=icon_name,
                timeout_ms=7000,
                urgency=1,
                mail_id=mail.id
            )
            notified = True
        except Exception:
            pass

        # 2. Vitre Shell EventBus Notification Popup
        try:
            from src.vitre_shell.core.event_bus import bus
            small_id = (hash(str(mail.id)) & 0x7FFFFFFF) or 1
            bus.emit("notification_popup", {
                "id": small_id,
                "app_name": _("Vitre Mail"),
                "summary": summary,
                "body": body,
                "icon": icon_name,
                "timeout_ms": 7000,
                "urgency": 1,
                "mail_id": mail.id
            })
            notified = True
        except Exception:
            pass

        # 3. System Tray Balloon / Desktop Toast Notification
        try:
            if self.isVisible():
                self.showMessage(
                    summary,
                    body,
                    QSystemTrayIcon.Information,
                    6000
                )
                notified = True
        except Exception:
            pass

        # 4. Standard Linux notify-send / gdbus fallback for external environments
        if not notified:
            try:
                if shutil.which("notify-send"):
                    subprocess.Popen([
                        "notify-send",
                        "-a", "Vitre Mail",
                        "-i", "mail",
                        summary,
                        body
                    ])
                elif shutil.which("gdbus"):
                    subprocess.Popen([
                        "gdbus", "call", "--session",
                        "--dest", "org.freedesktop.Notifications",
                        "--object-path", "/org/freedesktop/Notifications",
                        "--method", "org.freedesktop.Notifications.Notify",
                        "Vitre Mail", "0", "mail", summary, body, "[]", "{}", "7000"
                    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

        self.update_status()

    def _on_tray_activated(self, reason):
        # Left click or Double click toggles main window
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.window.isVisible() and not self.window.isMinimized():
                self.window.hide()
            else:
                self._show_window()

    def _on_message_clicked(self):
        """Called when user clicks the system tray balloon/toast notification."""
        self._show_window()
        if self._last_notified_mail_id:
            self._select_mail(self._last_notified_mail_id)

    def _on_bus_open_mail(self, data):
        """Called when user clicks a notification popup in Vitre Shell notification center."""
        self._show_window()
        if isinstance(data, dict) and data.get("mail_id"):
            self._select_mail(data["mail_id"])

    def _show_window(self):
        if self.window.isMinimized():
            self.window.showNormal()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def _open_compose(self):
        self._show_window()
        if hasattr(self.window, "content_widget"):
            self.window.content_widget.open_compose()

    def _select_mail(self, msg_id: str):
        try:
            if hasattr(self.window, "content_widget"):
                cw = self.window.content_widget
                # Switch to inbox
                cw.left_pane.select_inbox()
                # Select message
                cw.middle_pane.select_mail(msg_id)
        except Exception:
            pass

    def _force_quit(self):
        if hasattr(self.window, "force_quit"):
            self.window.force_quit()
        else:
            self.hide()
            QApplication.quit()
