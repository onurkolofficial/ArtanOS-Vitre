# -*- coding: utf-8 -*-
"""
Vitre Installer Views Package.
"""

from src.vitre_installer.views.confirm_dialog import InstallModeConfirmDialog
from src.vitre_installer.views.welcome_view import WelcomeStep
from src.vitre_installer.views.license_view import LicenseStep
from src.vitre_installer.views.language_view import LanguageKeyboardStep
from src.vitre_installer.views.timezone_view import TimezoneStep
from src.vitre_installer.views.disk_view import DiskStep
from src.vitre_installer.views.user_view import UserStep
from src.vitre_installer.views.summary_view import SummaryInstallStep
from src.vitre_installer.views.finish_view import FinishStep

__all__ = [
    "InstallModeConfirmDialog",
    "WelcomeStep",
    "LicenseStep",
    "LanguageKeyboardStep",
    "TimezoneStep",
    "DiskStep",
    "UserStep",
    "SummaryInstallStep",
    "FinishStep",
]
