# -*- coding: utf-8 -*-
"""
vitre-mail - Main Application Window & 3-Pane Content View
Combines Outlook-style 3-pane layout:
  1. Left Pane: Accounts & Collapsible Folders Navigation
  2. Middle Pane: Mail List & Filtering
  3. Right Pane: Mail Content Reader & Inline Composer
Derived from VitreWindow for frosted glass aesthetic, smooth lifecycle, and unified styling.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QFrame
)
from PySide6.QtGui import QKeySequence, QShortcut

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreCard,
    VitreText,
    VitreButton,
)
from src.vitre_mail.core.models import Account, MailMessage, FolderType
from src.vitre_mail.core.storage import MailStorage
from src.vitre_mail.controllers.mail_controller import MailController
from src.vitre_mail.layouts.left_pane import AccountsFoldersPane
from src.vitre_mail.views.middle_pane import MailListPane
from src.vitre_mail.views.right_pane import MailContentPane
from src.vitre_mail.views.dialogs import (
    ComposeMailDialog,
    AddAccountDialog,
    ManageAccountsDialog,
)


class MailContentWidget(QWidget):
    """
    Core 3-pane content widget for Vitre Mail.
    Embeddable in VitreWindowContainer or VitreMailWindow.
    """
    title_changed = Signal(str)

    def __init__(self, controller: Optional[MailController] = None, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("mailContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.has_internal_scroll = True
        self.setProperty("has_internal_scroll", True)
        self.setProperty("no_drag_scroll", True)
        self.setMinimumWidth(820)
        self.setMinimumHeight(520)

        self.controller = controller or MailController(parent=self)
        self.storage = self.controller.storage

        self._init_ui()
        self._connect_signals()
        self._setup_shortcuts()

        # Initial message selection
        self.middle_pane.select_first()

        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def cleanup(self):
        """Cleanup subscriptions on close."""
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root_layout = VitreLayout.horizontal(parent=self, spacing=0, margins=0)

        # 1. Leftmost pane: Accounts & Folders (~230px)
        self.left_pane = AccountsFoldersPane(self.storage, self)
        root_layout.addWidget(self.left_pane, 0)

        # Divider line
        div1 = VitreCard(parent=self)
        div1.setFixedWidth(1)
        div1.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: none;")
        root_layout.addWidget(div1, 0)

        # 2. Middle pane: Mail List (~360px)
        self.middle_pane = MailListPane(self.storage, self)
        root_layout.addWidget(self.middle_pane, 0)

        # Divider line
        div2 = VitreCard(parent=self)
        div2.setFixedWidth(1)
        div2.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: none;")
        root_layout.addWidget(div2, 0)

        # 3. Rightmost pane: Mail Content / Reader (expands, 1)
        self.right_pane = MailContentPane(self.storage, self)
        root_layout.addWidget(self.right_pane, 1)

    def _connect_signals(self):
        # Left -> Middle / Right
        self.left_pane.account_and_folder_selected.connect(self._on_account_and_folder_selected)
        self.left_pane.account_changed.connect(self._on_account_changed)
        self.left_pane.folder_changed.connect(self._on_folder_changed)
        self.left_pane.compose_requested.connect(self.open_compose)
        self.left_pane.add_account_requested.connect(self.open_add_account)
        self.left_pane.manage_accounts_requested.connect(self.open_manage_accounts)
        self.left_pane.account_removed.connect(self._on_account_removed)
        self.left_pane.refresh_requested.connect(self.refresh_all)

        # Middle -> Right
        self.middle_pane.mail_selected.connect(self._on_mail_selected)
        self.middle_pane.star_toggled.connect(self._on_middle_star_toggled)
        self.middle_pane.read_toggled.connect(self._on_middle_read_toggled)
        self.middle_pane.message_moved.connect(self._on_middle_message_moved)

        # Right -> Left / Middle / Actions
        self.right_pane.delete_requested.connect(self._on_right_delete_requested)
        self.right_pane.archive_requested.connect(self._on_right_archive_requested)
        self.right_pane.star_toggled.connect(self._on_right_star_toggled)
        self.right_pane.reply_requested.connect(self._on_reply_requested)
        self.right_pane.forward_requested.connect(self._on_forward_requested)
        self.right_pane.inline_message_sent.connect(self._on_inline_message_sent)
        self.right_pane.compose_requested.connect(self.open_compose)
        self.right_pane.add_account_requested.connect(self.open_add_account)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.open_compose)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self._reply_current)
        QShortcut(QKeySequence("Ctrl+Shift+R"), self, activated=self._forward_current)
        QShortcut(QKeySequence("Delete"), self, activated=self._delete_current)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self._archive_current)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.middle_pane.search_input.setFocus())
        QShortcut(QKeySequence("F5"), self, activated=self.refresh_all)

    # -------------------------------------------------------------------------
    # Navigation & Selection Handlers
    # -------------------------------------------------------------------------

    def _on_account_and_folder_selected(self, account: Optional[Account], folder_id: str):
        account_id = account.id if account else "__all__"
        self.controller.select_account_and_folder(account_id, folder_id)
        self.middle_pane.set_account_and_folder(account, folder_id)
        self.middle_pane.select_first()

    def _on_account_changed(self, account: Optional[Account]):
        account_id = account.id if account else "__all__"
        self.controller.select_account(account_id)
        self.middle_pane.set_account(account)
        self.middle_pane.select_first()

    def _on_folder_changed(self, folder_id: str):
        self.controller.select_folder(folder_id)
        self.middle_pane.set_folder(folder_id)
        self.middle_pane.select_first()

    def _on_mail_selected(self, msg_id: str):
        self.controller.select_message(msg_id)
        msg = self.storage.get_message(msg_id)
        self.right_pane.display_message(msg)
        self.left_pane.refresh_unread_counts()

    def _on_middle_star_toggled(self, msg_id: str):
        # The middle-pane card already persisted the new star state; toggling
        # it again here would immediately revert it.
        if self.right_pane.current_message and self.right_pane.current_message.id == msg_id:
            msg = self.storage.get_message(msg_id)
            if msg:
                self.right_pane.display_message(msg)

    def _on_middle_read_toggled(self, msg_id: str, is_read: bool = True):
        # Same as above: MailListPane already wrote the new read state.
        self.left_pane.refresh_unread_counts()
        # Re-displaying a message marks it read, so only refresh the reader
        # when the user actually marked it as read.
        if is_read and self.right_pane.current_message and self.right_pane.current_message.id == msg_id:
            msg = self.storage.get_message(msg_id)
            if msg:
                self.right_pane.display_message(msg)

    def _on_middle_message_moved(self, msg_id: str, target_folder: str):
        # Moving was already done by the middle pane.
        self.left_pane.refresh_unread_counts()

    def _on_right_delete_requested(self, msg_id: str):
        # MailContentPane already moved/deleted the message. Calling
        # controller.delete_message() again would permanently delete a message
        # that was only supposed to go to Trash.
        self.middle_pane.reload_messages()
        self.left_pane.refresh_unread_counts()
        self.right_pane.show_empty_state()

    def _on_right_archive_requested(self, msg_id: str):
        # Archive/spam has already been persisted by the reader pane.
        self.middle_pane.reload_messages()
        self.left_pane.refresh_unread_counts()
        if self.right_pane.current_message and self.right_pane.current_message.id == msg_id:
            self.right_pane.show_empty_state()

    def _on_right_star_toggled(self, msg_id: str):
        # The reader pane already toggled the state in storage.
        self.middle_pane.reload_messages()

    def _on_reply_requested(self, msg: MailMessage):
        self.open_compose(reply_to=msg, is_forward=False)

    def _on_forward_requested(self, msg: MailMessage):
        self.open_compose(reply_to=msg, is_forward=True)

    def _on_inline_message_sent(self, msg: MailMessage):
        self.left_pane.refresh_unread_counts()
        self.middle_pane.reload_messages()

    def _reply_current(self):
        msg = self.right_pane.current_message
        if msg:
            self.open_compose(reply_to=msg, is_forward=False)

    def _forward_current(self):
        msg = self.right_pane.current_message
        if msg:
            self.open_compose(reply_to=msg, is_forward=True)

    def _delete_current(self):
        msg = self.right_pane.current_message
        if msg:
            self._on_right_delete_requested(msg.id)

    def _archive_current(self):
        msg = self.right_pane.current_message
        if msg:
            self._on_right_archive_requested(msg.id)

    def _on_accounts_changed(self, *args):
        """Refreshes all three panes after an account is added or removed."""
        self.left_pane.refresh_all()
        self.middle_pane.reload_messages()
        # Do not discard an inline draft that is currently open.
        if self.right_pane.stack.currentWidget() is not self.right_pane.compose_view:
            self.right_pane.show_empty_state()

    def _on_account_removed(self, acc_id: str):
        self.middle_pane.set_account(None)
        self.middle_pane.set_folder(FolderType.INBOX)
        self._on_accounts_changed()
        self.middle_pane.select_first()

    # -------------------------------------------------------------------------
    # Navigation & Selection Handlers
    # -------------------------------------------------------------------------

    def open_message(self, msg_id: str) -> bool:
        """Selects a message by id (used by notification deep-links)."""
        msg = self.storage.get_message(msg_id)
        if not msg:
            return False
        account = self.storage.get_account(msg.account_id)
        self.middle_pane.set_account_and_folder(account, msg.folder)
        self.middle_pane.select_mail(msg_id)
        return True

    # -------------------------------------------------------------------------
    # Dialog Openers
    # -------------------------------------------------------------------------

    def open_compose(self, reply_to: Optional[MailMessage] = None, is_forward: bool = False):
        curr_acc = getattr(self.left_pane, "selected_account", None)
        if curr_acc is None and self.controller.current_account_id not in ("__all__", None):
            curr_acc = self.storage.get_account(self.controller.current_account_id)

        dlg = ComposeMailDialog(
            self.storage,
            default_account=curr_acc,
            reply_to_msg=reply_to,
            is_forward=is_forward,
            parent=self
        )
        dlg.mail_sent.connect(lambda msg: (self.left_pane.refresh_unread_counts(), self.middle_pane.reload_messages()))
        dlg.exec()

    def open_add_account(self):
        dlg = AddAccountDialog(self.storage, parent=self)
        dlg.account_added.connect(self._on_accounts_changed)
        dlg.exec()

    def open_manage_accounts(self):
        dlg = ManageAccountsDialog(self.storage, parent=self)
        dlg.account_removed.connect(self._on_account_removed)
        dlg.add_account_requested.connect(self.open_add_account)
        dlg.exec()

    def refresh_all(self):
        self.left_pane.refresh_all()
        self.middle_pane.reload_messages()

    def retranslate_ui(self, *args):
        if hasattr(self.left_pane, "retranslate_ui"):
            self.left_pane.retranslate_ui()
        if hasattr(self.middle_pane, "retranslate_ui"):
            self.middle_pane.retranslate_ui()
        if hasattr(self.right_pane, "retranslate_ui"):
            self.right_pane.retranslate_ui()


class VitreMailWindow(VitreWindow):
    """Standalone Application Window for Vitre Mail."""

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Mail"),
            icon="mail",
            width=1220,
            height=720,
            min_width=860,
            min_height=540,
            resizable=True,
            parent=parent,
        )
        self.theme = theme
        self.content_widget = MailContentWidget(theme=theme, parent=self)
        self.set_content_widget(self.content_widget)

    @property
    def left_pane(self):
        return self.content_widget.left_pane

    @property
    def middle_pane(self):
        return self.content_widget.middle_pane

    @property
    def right_pane(self):
        return self.content_widget.right_pane

    @property
    def controller(self):
        return self.content_widget.controller

    @property
    def storage(self):
        return self.content_widget.storage

    def retranslate_ui(self):
        self.set_title(_("Mail"))
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.cleanup()
        super().closeEvent(event)


def create_mail_widget(theme=None) -> MailContentWidget:
    """Factory creating an embedded mail widget for VitreWindowContainer."""
    return MailContentWidget(theme=theme)

