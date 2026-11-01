# -*- coding: utf-8 -*-
"""
Vitre Package Installer (vitre-debinstaller)
Native graphical Debian package manager for Artan Linux (Vitre Desktop Environment).
Powered by Vitre UI design tokens and modular clean architecture.
"""

from src.vitre_debinstaller.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, DEFAULT_WIDTH, DEFAULT_HEIGHT,
    DebStatus, InstallAction
)
from src.vitre_debinstaller.core.extractor import DebExtractor
from src.vitre_debinstaller.core.installer import InstallWorker
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)
from src.vitre_debinstaller.controllers.deb_controller import DebInstallerController
from src.vitre_debinstaller.views.main_view import (
    DebInstallerMainView, DebInstallerContentWidget
)
from src.vitre_debinstaller.window import (
    VitreDebInstallerWindow, DebInstallerWindow, create_debinstaller_widget
)
from src.vitre_debinstaller.app import VitreDebInstallerApp

__version__ = APP_VERSION

__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "__version__",
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "DebStatus",
    "InstallAction",
    "DebExtractor",
    "InstallWorker",
    "DebPackage",
    "DebInstallerStorage",
    "deb_installer_storage",
    "DebInstallerController",
    "DebInstallerMainView",
    "DebInstallerContentWidget",
    "VitreDebInstallerWindow",
    "DebInstallerWindow",
    "create_debinstaller_widget",
    "VitreDebInstallerApp",
]
