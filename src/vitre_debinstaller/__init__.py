# -*- coding: utf-8 -*-
"""
Vitre Package Installer Module
"""
from src.vitre_debinstaller.models import DebPackage, DebStatus
from src.vitre_debinstaller.extractor import DebExtractor
from src.vitre_debinstaller.installer import InstallWorker, InstallAction
from src.vitre_debinstaller.window import (
    DebInstallerWindow,
    VitreDebInstallerWindow,
    DebInstallerContentWidget,
    create_debinstaller_widget,
)

__version__ = "1.0.0.202610"

__all__ = [

    "DebPackage",
    "DebStatus",
    "DebExtractor",
    "InstallWorker",
    "InstallAction",
    "DebInstallerWindow",
    "VitreDebInstallerWindow",
    "DebInstallerContentWidget",
    "create_debinstaller_widget",
]
