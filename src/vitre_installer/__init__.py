# -*- coding: utf-8 -*-
"""
ArtanOS Frosted-Vitre UI System Installer (vitre-installer)
Provides a centered, non-movable, frosted-glass installation wizard for
installing ArtanOS to disk with Btrfs (@, @home, @snapshots) or ext4 support
and configuring the custom ArtanOS GRUB2 bootloader.
"""

from src.vitre_installer.app import VitreInstallerApp
from src.vitre_installer.window import VitreInstallerWindow
from src.vitre_installer.views.confirm_dialog import InstallModeConfirmDialog

__all__ = [
    "VitreInstallerApp",
    "VitreInstallerWindow",
    "InstallModeConfirmDialog",
]
