# -*- coding: utf-8 -*-
"""
vitre-mail - Central Mail Controller
Coordinates persistent storage, active account and folder selections,
message reading, searching, tagging, composing, and system notifications.
"""

from typing import List, Optional, Dict, Any
from PySide6.QtCore import QObject, Signal

from src.vitre_mail.core.models import (
    Account,
    MailMessage,
    Attachment,
    FolderType,
    AccountType,
)
from src.vitre_mail.core.storage import MailStorage
from src.vitre_shell.core.i18n import _


class MailController(QObject):
    """
    Decoupled controller for Vitre Mail business logic and state management.
    """
    account_changed = Signal(str)                  # (account_id or "__all__")
    folder_changed = Signal(str)                   # (folder_id)
    account_and_folder_selected = Signal(str, str) # (account_id, folder_id)
    message_selected = Signal(object)              # (Optional[MailMessage])
    messages_updated = Signal()
    accounts_updated = Signal()
    unread_counts_changed = Signal(dict)
    operation_completed = Signal(str, bool, str)   # (action, success, message)

    def __init__(self, storage: Optional[MailStorage] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.storage = storage or MailStorage()

        self.current_account_id: str = "__all__"
        self.current_folder: str = FolderType.INBOX
        self.current_message_id: Optional[str] = None
        self.search_query: str = ""
        self.filter_type: str = "all"  # "all", "unread", "starred", "attachment"

    # -------------------------------------------------------------------------
    # Account & Folder Navigation
    # -------------------------------------------------------------------------

    @property
    def accounts(self) -> List[Account]:
        return self.storage.get_accounts()

    @property
    def selected_message(self) -> Optional[MailMessage]:
        if self.current_message_id:
            return self.storage.get_message(self.current_message_id)
        return None

    def get_accounts(self) -> List[Account]:
        return self.storage.get_accounts()

    def get_account(self, acc_id: str) -> Optional[Account]:
        return self.storage.get_account(acc_id)

    def select_account(self, acc_id: str):
        self.current_account_id = acc_id
        self.account_changed.emit(acc_id)
        self.refresh_messages()

    def select_folder(self, folder: str):
        self.current_folder = folder
        self.folder_changed.emit(folder)
        self.refresh_messages()

    def select_account_and_folder(self, acc_id: str, folder: str):
        self.current_account_id = acc_id
        self.current_folder = folder
        self.account_and_folder_selected.emit(acc_id, folder)
        self.refresh_messages()

    def select_message(self, msg_or_id: Any):
        if hasattr(msg_or_id, "id"):
            msg_id = getattr(msg_or_id, "id")
        else:
            msg_id = str(msg_or_id) if msg_or_id else None

        self.current_message_id = msg_id
        if not msg_id:
            self.message_selected.emit(None)
            return

        msg = self.storage.get_message(msg_id)
        if msg:
            if not msg.is_read:
                self.storage.mark_read(msg_id, True)
                self.unread_counts_changed.emit(self.get_unread_counts())
            self.message_selected.emit(msg)
        else:
            self.message_selected.emit(None)

    # -------------------------------------------------------------------------
    # Queries & Filtering
    # -------------------------------------------------------------------------

    def get_filtered_messages(self) -> List[MailMessage]:
        acc_id = None if self.current_account_id == "__all__" else self.current_account_id
        msgs = self.storage.get_messages(account_id=acc_id, folder=self.current_folder)

        if self.search_query.strip():
            q = self.search_query.strip().lower()
            msgs = [
                m for m in msgs
                if q in m.subject.lower()
                or q in m.sender_name.lower()
                or q in m.sender_email.lower()
                or q in m.body_text.lower()
            ]

        if self.filter_type == "unread":
            msgs = [m for m in msgs if not m.is_read]
        elif self.filter_type == "starred":
            msgs = [m for m in msgs if m.is_starred]
        elif self.filter_type == "attachment":
            msgs = [m for m in msgs if m.has_attachments]

        return msgs

    def set_search_query(self, query: str):
        self.search_query = query
        self.refresh_messages()

    def set_filter_type(self, ftype: str):
        self.filter_type = ftype
        self.refresh_messages()

    def get_unread_counts(self) -> Dict[str, int]:
        """Returns unread message counts per account and folder."""
        counts = {"__all__": {}}
        for folder in FolderType.ALL:
            counts["__all__"][folder] = self.storage.get_unread_count(None, folder)

        for acc in self.storage.get_accounts():
            counts[acc.id] = {}
            for folder in FolderType.ALL:
                counts[acc.id][folder] = self.storage.get_unread_count(acc.id, folder)
        return counts

    def refresh_messages(self):
        self.messages_updated.emit()
        self.unread_counts_changed.emit(self.get_unread_counts())

    def refresh_all(self):
        self.accounts_updated.emit()
        self.refresh_messages()

    # -------------------------------------------------------------------------
    # Message Actions
    # -------------------------------------------------------------------------

    def toggle_star(self, msg_id: str) -> bool:
        new_state = self.storage.toggle_star(msg_id)
        self.refresh_messages()
        return new_state

    def toggle_read(self, msg_id: str) -> bool:
        msg = self.storage.get_message(msg_id)
        if msg:
            new_state = not msg.is_read
            self.storage.mark_read(msg_id, new_state)
            self.refresh_messages()
            return new_state
        return False

    def move_message(self, msg_id: str, target_folder: str):
        self.storage.move_message(msg_id, target_folder)
        self.refresh_messages()

    def delete_message(self, msg_id: str):
        self.storage.delete_message(msg_id)
        if self.current_message_id == msg_id:
            self.select_message(None)
        self.refresh_messages()

    def archive_message(self, msg_id: str):
        self.storage.move_message(msg_id, FolderType.ARCHIVE)
        if self.current_message_id == msg_id:
            self.select_message(None)
        self.refresh_messages()

    def send_message(self, message: MailMessage):
        self.storage.send_email(message)
        self.refresh_messages()
        self.operation_completed.emit("send", True, _("Message sent successfully."))
