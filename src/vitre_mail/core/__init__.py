# -*- coding: utf-8 -*-
"""
vitre-mail - Core Package
"""

from src.vitre_mail.core.constants import (
    DEFAULT_PANEL_WIDTH_LEFT,
    DEFAULT_PANEL_WIDTH_MIDDLE,
    DEFAULT_ACCOUNTS_PRESETS,
)
from src.vitre_mail.core.models import (
    AccountType,
    FolderType,
    Account,
    Attachment,
    MailMessage,
)
from src.vitre_mail.core.storage import MailStorage

__all__ = [
    "DEFAULT_PANEL_WIDTH_LEFT",
    "DEFAULT_PANEL_WIDTH_MIDDLE",
    "DEFAULT_ACCOUNTS_PRESETS",
    "AccountType",
    "FolderType",
    "Account",
    "Attachment",
    "MailMessage",
    "MailStorage",
]
