# -*- coding: utf-8 -*-
"""
vitre-mail - Modern Native Email Client for ArtanOS Vitre
Supports Outlook, Gmail, Hotmail, İş (Work/Exchange), Okul (University),
and Custom IMAP/SMTP accounts in a compact 3-pane layout.
"""

__version__ = "1.0.0.202610"


from .models import Account, AccountType, MailMessage, Attachment, FolderType
from .storage import MailStorage
from .window import MailContentWidget, VitreMailWindow, create_mail_widget

__all__ = [
    "Account",
    "AccountType",
    "MailMessage",
    "Attachment",
    "FolderType",
    "MailStorage",
    "MailContentWidget",
    "VitreMailWindow",
    "create_mail_widget",
]
