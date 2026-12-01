# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Core Constants & Status Enums
Defines application identifiers, geometry limits, status flags, and default configurations.
"""

from enum import Enum
from typing import Dict, Any

APP_ID = "vitre-debinstaller"
APP_TITLE = "Paket Yükleyici"
APP_VERSION = "1.0.0.202612"

DEFAULT_WIDTH = 780
DEFAULT_HEIGHT = 600
MIN_WIDTH = 620
MIN_HEIGHT = 480


class DebStatus(Enum):
    NOT_INSTALLED = "not_installed"
    INSTALLED_SAME = "installed_same"
    INSTALLED_OLDER = "installed_older"  # Host has older -> Upgrade available
    INSTALLED_NEWER = "installed_newer"  # Host has newer -> Downgrade


class InstallAction:
    INSTALL = "install"
    REINSTALL = "reinstall"
    REMOVE = "remove"


DEFAULT_CONFIG: Dict[str, Any] = {
    "simulate_mode": False,
    "auto_close_on_success": False,
    "auto_launch_desktop": False,
    "confirm_removal": True,
    "max_recent_packages": 10,
    "recent_packages": [],
}
