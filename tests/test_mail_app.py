# -*- coding: utf-8 -*-
"""
Tests for vitre-mail - Models, Storage, Logic, and UI Widget instantiation.
"""

import os
import sys
import unittest
import tempfile
import time
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Run Qt offscreen for headless testing
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QPushButton

from src.vitre_mail.models import Account, AccountType, MailMessage, Attachment, FolderType
from src.vitre_mail.storage import MailStorage


class TestMailModels(unittest.TestCase):
    def test_account_creation_and_dict(self):
        acc = Account(
            id="acc_test",
            name="Ahmet Yılmaz",
            email="ahmet@example.com",
            type=AccountType.GMAIL,
            avatar_color="#ea4335",
        )
        self.assertEqual(acc.name, "Ahmet Yılmaz")
        self.assertEqual(acc.type, "gmail")

        d = acc.to_dict()
        self.assertEqual(d["email"], "ahmet@example.com")

        restored = Account.from_dict(d)
        self.assertEqual(restored.id, "acc_test")
        self.assertEqual(restored.name, "Ahmet Yılmaz")

    def test_message_initials_and_formatting(self):
        msg = MailMessage(
            id="msg_1",
            account_id="acc_1",
            folder=FolderType.INBOX,
            sender_name="Onur Kol",
            sender_email="onur@example.com",
            recipient_email="test@example.com",
            subject="Test Başlığı",
            body_text="Bu bir test iletisidir.\nİkinci satır.",
            timestamp=time.time(),
        )
        self.assertEqual(msg.sender_initials(), "OK")
        self.assertTrue(len(msg.formatted_date()) > 0)
        self.assertTrue("test" in msg.snippet.lower())

    def test_attachment_formatting(self):
        att = Attachment(id="att_1", name="doc.pdf", size_bytes=2048)
        self.assertEqual(att.formatted_size(), "2.0 KB")
        att_mb = Attachment(id="att_2", name="archive.zip", size_bytes=1048576 * 3)
        self.assertEqual(att_mb.formatted_size(), "3.0 MB")


class TestMailStorage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name) / "test_mail_data.json"
        self.storage = MailStorage(data_file=self.data_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_seed_data(self):
        """Verifies clean initialization starts with 0 demo accounts and 0 mock messages."""
        accounts = self.storage.get_accounts()
        self.assertEqual(len(accounts), 0)
        inbox_msgs = self.storage.get_messages(folder=FolderType.INBOX)
        self.assertEqual(len(inbox_msgs), 0)

    def test_add_and_remove_account(self):
        new_acc = Account(
            id="acc_custom",
            name="Özel Şirket",
            email="info@sirket.com",
            type=AccountType.OTHER,
        )
        self.storage.add_account(new_acc)
        self.assertIsNotNone(self.storage.get_account("acc_custom"))

        # Remove
        removed = self.storage.remove_account("acc_custom")
        self.assertTrue(removed)
        self.assertIsNone(self.storage.get_account("acc_custom"))

    def test_message_filtering_and_search(self):
        acc = Account(id="acc_test", name="Test User", email="test@vitre.local", type=AccountType.OUTLOOK)
        self.storage.add_account(acc)

        m1 = MailMessage(
            id="msg_1", account_id="acc_test", folder=FolderType.INBOX,
            sender_name="Qt Project", sender_email="qt@example.com",
            recipient_email="test@vitre.local",
            subject="Qt 6 GUI Framework", body_text="Test with Qt",
            is_read=False, is_starred=True,
            attachments=[Attachment(id="a1", name="doc.pdf", size_bytes=1024)]
        )
        m2 = MailMessage(
            id="msg_2", account_id="acc_test", folder=FolderType.INBOX,
            sender_name="Python Core", sender_email="python@example.com",
            recipient_email="test@vitre.local",
            subject="Python Release", body_text="Release notes",
            is_read=True, is_starred=False,
            attachments=[]
        )
        self.storage.save_message(m1)
        self.storage.save_message(m2)

        # Search query
        results = self.storage.get_messages(search_query="Qt")
        self.assertTrue(any("Qt" in m.subject or "Qt" in m.body_text for m in results))

        # Unread filter
        unread = self.storage.get_messages(filter_type="unread")
        for m in unread:
            self.assertFalse(m.is_read)
        self.assertTrue(any(m.id == "msg_1" for m in unread))

        # Starred filter
        starred = self.storage.get_messages(filter_type="starred")
        for m in starred:
            self.assertTrue(m.is_starred)
        self.assertTrue(any(m.id == "msg_1" for m in starred))

        # Attachment filter
        with_att = self.storage.get_messages(filter_type="attachment")
        for m in with_att:
            self.assertGreater(len(m.attachments), 0)
        self.assertTrue(any(m.id == "msg_1" for m in with_att))

    def test_message_crud_and_status(self):
        acc = Account(id="acc_outlook", name="Onur Kol", email="onur.kol@outlook.com", type=AccountType.OUTLOOK)
        self.storage.add_account(acc)

        msg = MailMessage(
            id="msg_crud", account_id="acc_outlook", folder=FolderType.INBOX,
            sender_name="Friend", sender_email="friend@example.com",
            recipient_email="onur.kol@outlook.com",
            subject="Hello", body_text="How are you?",
            is_read=False, is_starred=False
        )
        self.storage.save_message(msg)

        msgs = self.storage.get_messages(folder=FolderType.INBOX)
        self.assertTrue(len(msgs) > 0)
        target_msg = msgs[0]

        # Toggle star
        initial_star = target_msg.is_starred
        new_star = self.storage.toggle_star(target_msg.id)
        self.assertEqual(new_star, not initial_star)

        # Mark read
        self.storage.set_read_status(target_msg.id, True)
        self.assertTrue(self.storage.get_message(target_msg.id).is_read)

        # Move to trash
        self.storage.move_message(target_msg.id, FolderType.TRASH)
        self.assertEqual(self.storage.get_message(target_msg.id).folder, FolderType.TRASH)

        # Send new message
        send_msg = MailMessage(
            id="",
            account_id="acc_outlook",
            folder=FolderType.SENT,
            sender_name="Onur Kol",
            sender_email="onur.kol@outlook.com",
            recipient_email="friend@example.com",
            subject="Test Gönderisi",
            body_text="İçerik mesajı",
        )
        self.storage.send_email(send_msg)
        sent_items = self.storage.get_messages(account_id="acc_outlook", folder=FolderType.SENT)
        self.assertTrue(any(m.subject == "Test Gönderisi" for m in sent_items))


class TestMailUIWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_create_mail_widget(self):
        from src.vitre_mail.window import create_mail_widget, MailContentWidget
        widget = create_mail_widget()
        self.assertIsInstance(widget, MailContentWidget)
        self.assertIsNotNone(widget.left_pane)
        self.assertIsNotNone(widget.middle_pane)
        self.assertIsNotNone(widget.right_pane)

        # In clean install without accounts:
        # Adding an account dynamically tests tree section building and folder switching
        test_acc = Account(id="acc_dyn", name="Test User", email="user@vitre.local", type=AccountType.OUTLOOK)
        widget.storage.add_account(test_acc)
        widget.left_pane.refresh_accounts_combo()

        # Check accounts tree sections
        accounts = widget.storage.get_accounts()
        self.assertGreater(len(accounts), 0)
        self.assertIn(test_acc.id, widget.left_pane.account_sections)

        # Switch folder via account tree
        sec = widget.left_pane.account_sections[test_acc.id]
        sec._on_folder_clicked(FolderType.STARRED)
        self.assertEqual(widget.middle_pane.current_folder, FolderType.STARRED)
        self.assertEqual(widget.middle_pane.current_account.id, test_acc.id)

        # Select unified inbox
        widget.left_pane._select_unified()
        self.assertIsNone(widget.middle_pane.current_account)

        # Test inline compose toggle in right pane
        widget.open_compose()
        self.assertEqual(widget.right_pane.stack.currentWidget(), widget.right_pane.compose_view)
        widget.right_pane.compose_view.canceled.emit()
        self.assertEqual(widget.right_pane.stack.currentWidget(), widget.right_pane.reader_page)

        widget.deleteLater()

    def test_compose_dialog_init(self):
        from src.vitre_mail.compose_dialog import ComposeMailDialog
        storage = MailStorage()
        dlg = ComposeMailDialog(storage)
        self.assertIsNotNone(dlg.editor)
        self.assertIsNotNone(dlg.to_input)
        dlg.deleteLater()

    def test_account_dialog_init(self):
        from src.vitre_mail.account_dialog import AddAccountDialog, ManageAccountsDialog
        storage = MailStorage()
        dlg = AddAccountDialog(storage)
        self.assertIsNotNone(dlg.email_input)
        self.assertIn(AccountType.OUTLOOK, dlg.provider_cards)
        dlg.deleteLater()

        dlg_m = ManageAccountsDialog(storage)
        self.assertIsNotNone(dlg_m.cards_container)
        dlg_m.deleteLater()

    def test_content_widget_account_removal_flow(self):
        """Verifies that removing an account updates MailContentWidget across all panes."""
        from src.vitre_mail.window import MailContentWidget

        with tempfile.TemporaryDirectory() as tmp_dir:
            data_file = Path(tmp_dir) / "test_mail.json"
            storage = MailStorage(data_file=data_file)
            acc = Account(id="acc_del_flow", name="Silinecek", email="delete@vitre.local", type=AccountType.OUTLOOK)
            storage.add_account(acc)

            widget = MailContentWidget()
            widget.storage = storage
            widget.left_pane.storage = storage
            widget.middle_pane.storage = storage
            widget.right_pane.storage = storage
            widget.left_pane.refresh_accounts_combo()

            widget.show()
            self.app.processEvents()

            # Remove the account
            storage.remove_account("acc_del_flow")
            widget._on_account_removed("acc_del_flow")
            self.app.processEvents()

            # Check left pane and right pane state
            self.assertEqual(len(widget.left_pane.account_sections), 0)
            self.assertTrue(widget.right_pane.empty_widget.isVisible())
            self.assertIn("Vitre Mail'e Hoş Geldiniz", widget.right_pane.empty_title.text())

            widget.deleteLater()

    def test_elided_label_and_card_layout(self):
        from src.vitre_mail.middle_pane import ElidedLabel, MailCardWidget
        msg = MailMessage(
            id="msg_long",
            account_id="acc_outlook",
            folder=FolderType.INBOX,
            sender_name="Mühendislik Direktörlüğü Çok Uzun İsimli Departman Birimi",
            sender_email="dev@example.com",
            recipient_email="me@example.com",
            subject="ArtanOS Vitre 2026.4 Sürüm Takvimi ve Yerel Mail İstemcisi Geliştirme Notları Detaylı Rapor",
            body_text="İçerik",
            snippet="Merhaba Onur, ArtanOS Vitre sürüm takvimimize göre 'vitre-mail' istemcisinin arayüz tasarımını inceliyoruz.",
        )
        card = MailCardWidget(msg)
        card.resize(360, 72)
        card.show()
        self.app.processEvents()

        # Check elision
        self.assertTrue(card.sender_label.text().startswith("Mühendislik"))
        # Subject should be elided with ellipsis
        self.assertTrue(card.subject_label.text().endswith("…") or "…" in card.subject_label.text() or card.subject_label.text().endswith("..."))
        # Date and star are present and aligned
        self.assertIsNotNone(card.date_label)
        self.assertIsNotNone(card.star_btn)
        self.assertIsNotNone(card.unread_dot)
        card.deleteLater()

    def test_download_attachment_call(self):
        from unittest.mock import patch
        from src.vitre_mail.right_pane import MailContentPane
        from PySide6.QtWidgets import QFileDialog

        storage = MailStorage()
        pane = MailContentPane(storage)
        att = Attachment(id="att_test", name="test_doc.pdf", size_bytes=512)

        # Mock QFileDialog.getSaveFileName to return None (user canceled) and ensure no UnboundLocalError occurs
        with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")) as mock_save:
            try:
                pane._on_download_attachment(att)
            except UnboundLocalError as e:
                self.fail(f"_on_download_attachment raised UnboundLocalError: {e}")
            mock_save.assert_called_once()
        pane.deleteLater()

    def test_card_context_menu(self):
        from unittest.mock import patch
        from src.vitre_mail.middle_pane import MailCardWidget
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from PySide6.QtCore import QPoint

        msg = MailMessage(
            id="msg_ctx",
            account_id="acc_outlook",
            folder=FolderType.INBOX,
            sender_name="GitHub",
            sender_email="notifications@github.com",
            recipient_email="me@example.com",
            subject="Test Context Menu",
            body_text="Body",
            snippet="Snippet",
            is_read=False,
            is_starred=False,
        )
        card = MailCardWidget(msg)
        card.show()
        self.app.processEvents()

        # Mock menu.exec to verify actions without blocking
        with patch.object(QVitreMenu, "exec") as mock_exec:
            card._show_context_menu(QPoint(10, 10))
            mock_exec.assert_called_once()

        card.deleteLater()

    def test_alert_on_invalid_account(self):
        """Verifies that invalid account input triggers QVitreAlert parented to dialog."""
        from src.vitre_mail.account_dialog import AddAccountDialog
        from src.vitre_shell.qvitre.alert import QVitreAlert
        from unittest.mock import patch

        storage = MailStorage()
        dlg = AddAccountDialog(storage)
        dlg.email_input.setText("invalid-email-address")

        with patch.object(QVitreAlert, "warning", wraps=QVitreAlert.warning) as mock_warn:
            dlg._save_account()
            mock_warn.assert_called_once()
            call_kw = mock_warn.call_args[1]
            self.assertEqual(call_kw.get("parent"), dlg)
            self.assertEqual(call_kw.get("title"), "Geçersiz E-posta")

        dlg.deleteLater()

    def test_tray_and_background_mode(self):
        """Verifies that VitreMailWindow supports start_in_tray and minimizes to tray on close."""
        from src.vitre_mail.window import VitreMailWindow
        from PySide6.QtGui import QCloseEvent

        win = VitreMailWindow(start_in_tray=True)
        self.assertTrue(win.isHidden())
        self.assertIsNotNone(win.tray_icon)

        # Show window
        win.show()
        self.assertTrue(win.isVisible())

        # Simulate close event
        close_ev = QCloseEvent()
        win.closeEvent(close_ev)
        # Should be ignored (minimized to tray)
        self.assertFalse(close_ev.isAccepted())
        self.assertTrue(win.isHidden())

        # Clean up
        win.force_quit()

    def test_new_mail_notification_dispatch(self):
        """Verifies that arriving email triggers desktop notification displaying mail subject."""
        from src.vitre_mail.window import VitreMailWindow
        from unittest.mock import patch

        win = VitreMailWindow(start_in_tray=True)
        self.assertIsNotNone(win.tray_icon)

        test_subject = "Önemli Sistem Güvenlik Bildirimi"
        new_mail = win.content_widget.storage.simulate_incoming_mail(
            subject=test_subject,
            sender_name="Artan Güvenlik",
            sender_email="security@artanos.org",
            body_text="Yeni bir mail bildirimi testi."
        )

        with patch.object(win.tray_icon, "showMessage") as mock_tray_msg:
            with patch("src.vitre_shell.services.notifications.notification_service.notify") as mock_notif_srv:
                win.tray_icon.check_new_mail()
                # Verify notification was sent with subject
                mock_notif_srv.assert_called()
                call_args = mock_notif_srv.call_args
                self.assertIn(test_subject, str(call_args))

        win.force_quit()

    def test_autostart_desktop_entry(self):
        """Verifies that vitre-mail autostart entry exists and is registered."""
        from src.vitre_sysman.autostart import list_entries

        autostart_desktop = PROJECT_ROOT / "config" / "xdg" / "autostart" / "vitre-mail.desktop"
        self.assertTrue(autostart_desktop.is_file(), f"Autostart desktop file missing: {autostart_desktop}")

        content = autostart_desktop.read_text(encoding="utf-8")
        self.assertIn("Exec=vitre-mail --background", content)
        self.assertIn("Icon=mail", content)

        # Verify discoverability in sysman collector / list_entries
        entries = list_entries()
        mail_entry = next((e for e in entries if "vitre-mail" in e.get("id", "") or "vitre-mail" in e.get("exec", "")), None)
        self.assertIsNotNone(mail_entry, "vitre-mail not discovered in autostart entries")
        self.assertTrue(mail_entry.get("enabled", False))


class TestMailTrayServiceAndShell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_mail_tray_service_lifecycle(self):
        """Verifies in-process MailTrayService starts, emits status, and notifies."""
        from unittest.mock import patch
        from src.vitre_shell.services.mail_tray_service import MailTrayService

        svc = MailTrayService()
        self.assertTrue(svc.is_available())

        status = svc.refresh_status()
        self.assertIn("unread", status)
        self.assertIn("tooltip", status)

        # Incoming mail notification test
        test_sub = "Entegrasyon Test Mesajı"
        with patch("src.vitre_shell.services.notifications.notification_service.notify") as mock_notify:
            new_mail = svc.storage.simulate_incoming_mail(
                subject=test_sub,
                sender_name="Vitre Test",
                sender_email="test@artanos.org"
            )
            svc.notify_new_mail(new_mail)
            mock_notify.assert_called()
            call_args = mock_notify.call_args
            self.assertIn(test_sub, str(call_args))

        svc.stop()

    def test_mail_pill_creation_and_update(self):
        """Verifies MailPill on panel updates unread badge and tooltip."""
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.components.panel import MailPill

        theme = Theme(config)
        pill = MailPill(theme)
        self.assertEqual(pill.objectName(), "mailPill")

        # Test status update
        pill._on_mail_updated({"unread": 5, "tooltip": "5 okunmamış ileti"})
        self.assertEqual(pill._unread_count, 5)
        self.assertEqual(pill.text_lbl.text(), "5")
        self.assertTrue(pill.text_lbl.isVisible())

        # Reset to 0
        pill._on_mail_updated({"unread": 0, "tooltip": "Tüm iletiler okundu"})
        self.assertEqual(pill._unread_count, 0)
        self.assertFalse(pill.text_lbl.isVisible())

    def test_shell_background_launch_no_window(self):
        """Verifies that launching vitre-mail with --background does NOT open any window."""
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.main import Desktop

        bridge = ServiceBridge()
        theme = Theme(config)
        desk = Desktop(bridge, theme)

        # Launch with --background
        res = desk.bridge.launch_app("vitre-mail --background")
        self.assertTrue(res)
        windows = desk.window_manager.get_windows_for_app("vitre-mail")
        self.assertEqual(len(windows), 0, "vitre-mail window must not open on background launch")

        # Autostart run must not open window either
        desk._launch_autostart_apps()
        windows_after = desk.window_manager.get_windows_for_app("vitre-mail")
        self.assertEqual(len(windows_after), 0, "vitre-mail window must not open during autostart")

        desk.close()

    def test_account_removal_from_left_pane(self):
        """Verifies account removal via left pane confirm_and_remove_account and QVitreAlert."""
        from src.vitre_mail.left_pane import AccountsFoldersPane
        from src.vitre_shell.qvitre.alert import QVitreAlert

        with tempfile.TemporaryDirectory() as tmp_dir:
            data_file = Path(tmp_dir) / "test_mail.json"
            storage = MailStorage(data_file=data_file)

            acc1 = Account(id="acc_rem1", name="Hesap 1", email="hesap1@vitre.local", type=AccountType.OUTLOOK)
            acc2 = Account(id="acc_rem2", name="Hesap 2", email="hesap2@vitre.local", type=AccountType.GMAIL)
            storage.add_account(acc1)
            storage.add_account(acc2)

            pane = AccountsFoldersPane(storage)
            self.assertEqual(len(pane.account_sections), 2)
            self.assertEqual(pane.selected_account.id, "acc_rem1")

            # Track removal signal
            removed_ids = []
            pane.account_removed.connect(lambda aid: removed_ids.append(aid))

            # Confirm and remove acc1
            alert = pane.confirm_and_remove_account(acc1)
            self.assertIsInstance(alert, QVitreAlert)
            self.assertIn("hesap1@vitre.local", alert.lbl_msg.text())

            # Accept alert
            alert.accepted.emit()

            # Check storage and UI updates
            self.assertIsNone(storage.get_account("acc_rem1"))
            self.assertEqual(removed_ids, ["acc_rem1"])
            self.assertNotIn("acc_rem1", pane.account_sections)
            self.assertEqual(pane.selected_account.id, "acc_rem2")

            alert.deleteLater()
            pane.deleteLater()

    def test_manage_accounts_dialog_flow(self):
        """Verifies ManageAccountsDialog displays accounts and allows removal."""
        from src.vitre_mail.account_dialog import ManageAccountsDialog
        from src.vitre_shell.qvitre.alert import QVitreAlert

        with tempfile.TemporaryDirectory() as tmp_dir:
            data_file = Path(tmp_dir) / "test_mail.json"
            storage = MailStorage(data_file=data_file)

            acc = Account(id="acc_manage1", name="Yönetici", email="admin@vitre.local", type=AccountType.WORK)
            storage.add_account(acc)

            dlg = ManageAccountsDialog(storage)
            self.assertEqual(len(storage.get_accounts()), 1)

            # Trigger removal
            alert = dlg._confirm_and_remove(acc)
            self.assertIsInstance(alert, QVitreAlert)
            alert.accepted.emit()

            # Account should be removed and empty state shown
            self.assertEqual(len(storage.get_accounts()), 0)
            self.assertIsNone(storage.get_account("acc_manage1"))

            alert.deleteLater()
            dlg.deleteLater()

    def test_left_pane_options_and_manage_button(self):
        """Verifies header button options and bottom manage button in left pane."""
        from src.vitre_mail.left_pane import AccountsFoldersPane, AccountHeaderButton

        with tempfile.TemporaryDirectory() as tmp_dir:
            data_file = Path(tmp_dir) / "test_mail.json"
            storage = MailStorage(data_file=data_file)

            acc = Account(id="acc_btn_test", name="Test User", email="user@vitre.local", type=AccountType.OUTLOOK)
            storage.add_account(acc)

            pane = AccountsFoldersPane(storage)
            self.assertIn("acc_btn_test", pane.account_sections)
            sec = pane.account_sections["acc_btn_test"]

            # Header button has options button
            self.assertIsInstance(sec.header_btn.options_btn, QPushButton)
            self.assertEqual(sec.header_btn.options_btn.text(), "···")

            # Bottom manage accounts button exists
            self.assertIsNotNone(pane.manage_acc_btn)
            manage_called = []
            pane.manage_accounts_requested.connect(lambda: manage_called.append(True))
            pane.manage_acc_btn.click()
            self.assertTrue(manage_called)

            pane.deleteLater()


if __name__ == "__main__":
    unittest.main()

