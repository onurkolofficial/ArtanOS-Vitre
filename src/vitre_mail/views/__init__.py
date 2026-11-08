# -*- coding: utf-8 -*-
"""
vitre-mail - Views Package
"""

from src.vitre_mail.views.middle_pane import MailListPane, MailCardWidget
from src.vitre_mail.views.right_pane import MailContentPane, AttachmentChip
from src.vitre_mail.views.dialogs import (
    ComposeMailDialog,
    ProviderCard,
    AddAccountDialog,
    ManageAccountsDialog,
)
from src.vitre_mail.views.main_window import (
    VitreMailWindow,
    MailContentWidget,
    create_mail_widget,
)

__all__ = [
    "MailListPane",
    "MailCardWidget",
    "MailContentPane",
    "AttachmentChip",
    "ComposeMailDialog",
    "ProviderCard",
    "AddAccountDialog",
    "ManageAccountsDialog",
    "VitreMailWindow",
    "MailContentWidget",
    "create_mail_widget",
]

