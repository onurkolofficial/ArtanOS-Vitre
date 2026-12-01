# -*- coding: utf-8 -*-
"""
Tests for Vitre Mail (vitre_mail) Architecture & Vitre UI Migration
Verifies:
- Standard Vitre UI architecture: controllers, core, layouts, tray, views, main.py
- VitreMailWindow inherits VitreWindow
- MailContentWidget and create_mail_widget factory
- MailController message/folder/account state management
- VitreMailApp inherits VitreApplication
- Absence of legacy root files: account_dialog.py, compose_dialog.py, left_pane.py,
  middle_pane.py, right_pane.py, models.py, storage.py, tray.py, window.py
- 3-pane subcomponents (AccountsFoldersPane, MailListPane, MailContentPane)
- Dialogs (ComposeMailDialog, AddAccountDialog, ManageAccountsDialog)
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(["test_mail", "-platform", "offscreen"])

from src.vitre_ui import VitreWindow, VitreApplication
from src.vitre_mail.views.main_window import VitreMailWindow, MailContentWidget, create_mail_widget
from src.vitre_mail.controllers.mail_controller import MailController
from src.vitre_mail.core.models import Account, AccountType, MailMessage, FolderType
from src.vitre_mail.core.storage import MailStorage
from src.vitre_mail.layouts.left_pane import AccountsFoldersPane
from src.vitre_mail.views.middle_pane import MailListPane
from src.vitre_mail.views.right_pane import MailContentPane
from src.vitre_mail.views.dialogs import (
    ComposeMailDialog,
    AddAccountDialog,
    ManageAccountsDialog,
)
from src.vitre_mail.main import VitreMailApp


class TestVitreMailArchitecture(unittest.TestCase):
    def test_directory_structure(self):
        mail_dir = Path(__file__).resolve().parent.parent / "src" / "vitre_mail"
        self.assertTrue((mail_dir / "controllers").is_dir(), "controllers directory missing")
        self.assertTrue((mail_dir / "core").is_dir(), "core directory missing")
        self.assertTrue((mail_dir / "layouts").is_dir(), "layouts directory missing")
        self.assertTrue((mail_dir / "tray").is_dir(), "tray directory missing")
        self.assertTrue((mail_dir / "views").is_dir(), "views directory missing")

        # Verify legacy root files are completely removed
        legacy_files = [
            "account_dialog.py",
            "compose_dialog.py",
            "left_pane.py",
            "middle_pane.py",
            "right_pane.py",
            "models.py",
            "storage.py",
            "tray.py",
            "window.py",
        ]
        for f in legacy_files:
            self.assertFalse((mail_dir / f).exists(), f"Legacy file '{f}' should have been removed")

    def test_window_inheritance(self):
        self.assertTrue(issubclass(VitreMailWindow, VitreWindow))

    def test_app_inheritance(self):
        self.assertTrue(issubclass(VitreMailApp, VitreApplication))

    def test_controller_operations(self):
        ctrl = MailController()
        self.assertIsNotNone(ctrl.storage)
        self.assertIsNotNone(ctrl.accounts)

        # Message selection and read state
        messages = ctrl.get_filtered_messages()
        self.assertIsInstance(messages, list)
        if messages:
            target_msg = messages[0]
            ctrl.select_message(target_msg)
            self.assertEqual(ctrl.selected_message, target_msg)

            # Test star toggle
            prev_starred = target_msg.starred
            new_starred = ctrl.toggle_star(target_msg.id)
            self.assertEqual(new_starred, not prev_starred)

        # Search query filter
        ctrl.set_search_query("test-query-search")
        self.assertEqual(ctrl.search_query, "test-query-search")
        ctrl.set_search_query("")

    def test_content_widget_and_window_instantiation(self):
        win = VitreMailWindow()
        self.assertIsNotNone(win)
        self.assertIsNotNone(win.content_widget)
        self.assertIsInstance(win.content_widget, MailContentWidget)
        self.assertIsNotNone(win.left_pane)
        self.assertIsNotNone(win.middle_pane)
        self.assertIsNotNone(win.right_pane)
        self.assertIsNotNone(win.controller)
        self.assertIsNotNone(win.storage)
        win.close()

    def test_create_mail_widget_factory(self):
        w = create_mail_widget()
        self.assertIsInstance(w, MailContentWidget)
        w.cleanup()

    def test_dialogs_classes(self):
        self.assertTrue(issubclass(ComposeMailDialog, object))
        self.assertTrue(issubclass(AddAccountDialog, object))
        self.assertTrue(issubclass(ManageAccountsDialog, object))

    def _make_widget(self, tmpdir: str, with_account: bool = False):
        storage = MailStorage(Path(tmpdir) / "mail_data.json")
        ctrl = MailController(storage=storage)
        widget = MailContentWidget(controller=ctrl)
        if with_account:
            acc = storage.add_account(Account(
                id="", name="Test", email="test@example.com", type=AccountType.OTHER
            ))
            widget._on_accounts_changed()
            return widget, storage, acc
        return widget, storage, None

    def test_empty_state_actions_open_dialogs(self):
        """The reader pane's Add Account / Write buttons must be wired."""
        with tempfile.TemporaryDirectory() as td:
            widget, storage, _ = self._make_widget(td, with_account=False)

            with patch("src.vitre_mail.views.main_window.AddAccountDialog") as add_cls:
                widget.right_pane.empty_action_btn.click()
                self.assertTrue(add_cls.called)

            acc = storage.add_account(Account(
                id="", name="Test", email="test@example.com", type=AccountType.OTHER
            ))
            widget._on_accounts_changed()
            with patch("src.vitre_mail.views.main_window.ComposeMailDialog") as compose_cls:
                widget.right_pane.empty_action_btn.click()
                self.assertTrue(compose_cls.called)
                self.assertIs(compose_cls.call_args.kwargs.get("default_account"), acc)

    def test_reader_actions_are_not_applied_twice(self):
        """Star/read/delete must be persisted once, not reverted or purged."""
        with tempfile.TemporaryDirectory() as td:
            widget, storage, acc = self._make_widget(td, with_account=True)
            msg = storage.save_message(MailMessage(
                id="", account_id=acc.id, folder=FolderType.INBOX,
                sender_name="Sender", sender_email="s@example.com",
                recipient_email="test@example.com", subject="Hello", body_text="Body",
            ))
            widget.middle_pane.reload_messages()

            widget.middle_pane._on_card_star_clicked(msg.id)
            self.assertTrue(storage.get_message(msg.id).is_starred)

            before_read = storage.get_message(msg.id).is_read
            widget.middle_pane._on_card_action_requested("toggle_read", msg.id)
            self.assertNotEqual(storage.get_message(msg.id).is_read, before_read)

            widget.right_pane.display_message(storage.get_message(msg.id))
            widget.right_pane._on_star()
            self.assertFalse(storage.get_message(msg.id).is_starred)

            widget.right_pane._on_delete()
            deleted = storage.get_message(msg.id)
            self.assertIsNotNone(deleted)
            self.assertEqual(deleted.folder, FolderType.TRASH)

    def test_open_message_deep_link(self):
        with tempfile.TemporaryDirectory() as td:
            widget, storage, acc = self._make_widget(td, with_account=True)
            msg = storage.save_message(MailMessage(
                id="", account_id=acc.id, folder=FolderType.INBOX,
                sender_name="Sender", sender_email="s@example.com",
                recipient_email="test@example.com", subject="Deep", body_text="Body",
            ))
            self.assertTrue(widget.open_message(msg.id))
            self.assertEqual(widget.right_pane.current_message.id, msg.id)

    def test_controller_send_message(self):
        with tempfile.TemporaryDirectory() as td:
            storage = MailStorage(Path(td) / "mail.json")
            acc = storage.add_account(Account(
                id="", name="Test", email="test@example.com", type=AccountType.OTHER
            ))
            ctrl = MailController(storage=storage)
            msg = MailMessage(
                id="", account_id=acc.id, folder=FolderType.SENT,
                sender_name=acc.name, sender_email=acc.email,
                recipient_email="dest@example.com", subject="Sent", body_text="Body",
            )
            ctrl.send_message(msg)
            self.assertIsNotNone(storage.get_message(msg.id))
            self.assertEqual(storage.get_message(msg.id).folder, FolderType.SENT)

    def test_background_sync_reloads_external_changes(self):
        """The shell poller must see messages written by the mail window process."""
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "mail.json"
            writer = MailStorage(path)
            reader = MailStorage(path)

            acc = writer.add_account(Account(
                id="", name="Test", email="test@example.com", type=AccountType.OTHER
            ))
            msg = writer.save_message(MailMessage(
                id="", account_id=acc.id, folder=FolderType.INBOX,
                sender_name="Sender", sender_email="s@example.com",
                recipient_email="test@example.com", subject="Sync", body_text="Body",
            ))

            self.assertIsNone(reader.get_message(msg.id))
            new_messages = reader.check_for_new_messages()
            self.assertIsNotNone(reader.get_message(msg.id))
            self.assertEqual([m.id for m in new_messages], [msg.id])

    def test_mail_notification_carries_mail_id(self):
        from src.vitre_shell.services.mail_tray_service import MailTrayService
        with tempfile.TemporaryDirectory() as td:
            storage = MailStorage(Path(td) / "mail.json")
            with patch("src.vitre_shell.services.mail_tray_service.MailStorage", return_value=storage):
                service = MailTrayService()
            msg = MailMessage(
                id="msg_notify_1", account_id="acc_1", folder=FolderType.INBOX,
                sender_name="Sender", sender_email="s@example.com",
                recipient_email="test@example.com", subject="New mail", body_text="Body",
            )
            with patch("src.vitre_shell.services.notifications.notification_service.notify") as notify_mock, \
                 patch("src.vitre_shell.services.audio.audio_service.play_sound"):
                service.notify_new_mail(msg)
            self.assertEqual(notify_mock.call_args.kwargs.get("mail_id"), msg.id)


if __name__ == "__main__":
    unittest.main()

