# -*- coding: utf-8 -*-
"""
vitre-mail - Core Constants
"""

from src.vitre_mail.core.models import AccountType, FolderType

DEFAULT_PANEL_WIDTH_LEFT = 240
DEFAULT_PANEL_WIDTH_MIDDLE = 360

DEFAULT_ACCOUNTS_PRESETS = [
    AccountType.OUTLOOK,
    AccountType.GMAIL,
    AccountType.HOTMAIL,
    AccountType.WORK,
    AccountType.SCHOOL,
    AccountType.OTHER,
]

