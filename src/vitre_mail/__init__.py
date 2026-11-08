# -*- coding: utf-8 -*-
"""
vitre-mail - Modern Native Email Client for ArtanOS Vitre
Built on Vitre UI & Artan OS Application Architecture.
Provides 3-pane email navigation, multi-account support, acrylic/frosted styling,
and system tray integration.
"""

__version__ = "1.0.0.202611"

from .core.models import (
    Account,
    AccountType,
    MailMessage,
    Attachment,
    FolderType,
)
from .core.storage import MailStorage
from .controllers.mail_controller import MailController
from .views.main_window import (
    MailContentWidget,
    VitreMailWindow,
    create_mail_widget,
)
from .views.dialogs import (
    ComposeMailDialog,
    AddAccountDialog,
    ManageAccountsDialog,
)

__all__ = [
    "Account",
    "AccountType",
    "MailMessage",
    "Attachment",
    "FolderType",
    "MailStorage",
    "MailController",
    "MailContentWidget",
    "VitreMailWindow",
    "create_mail_widget",
    "ComposeMailDialog",
    "AddAccountDialog",
    "ManageAccountsDialog",
]
