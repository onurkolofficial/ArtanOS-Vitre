# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Views Module
"""

from src.vitre_debinstaller.views.drop_zone_view import DebDropZoneView
from src.vitre_debinstaller.views.package_view import DebPackageDetailsView
from src.vitre_debinstaller.views.settings_view import DebInstallerSettingsView
from src.vitre_debinstaller.views.main_view import (
    DebInstallerMainView, DebInstallerContentWidget
)

__all__ = [
    "DebDropZoneView",
    "DebPackageDetailsView",
    "DebInstallerSettingsView",
    "DebInstallerMainView",
    "DebInstallerContentWidget",
]
