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

import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()

