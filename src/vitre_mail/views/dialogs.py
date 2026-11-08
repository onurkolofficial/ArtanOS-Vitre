# -*- coding: utf-8 -*-
"""
vitre-mail - Dialogs Module
Exports ComposeMailDialog, AddAccountDialog, ManageAccountsDialog, and ProviderCard.
"""

from src.vitre_mail.views.compose_dialog import ComposeMailDialog
from src.vitre_mail.views.account_dialog import (
    ProviderCard,
    AddAccountDialog,
    ManageAccountsDialog,
)

__all__ = [
    "ComposeMailDialog",
    "ProviderCard",
    "AddAccountDialog",
    "ManageAccountsDialog",
]

