# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Data Models & Status Enums
Represents parsed Debian (.deb) package metadata, dependencies, and installation states.
"""

from enum import Enum
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional


class DebStatus(Enum):
    NOT_INSTALLED = "not_installed"
    INSTALLED_SAME = "installed_same"
    INSTALLED_OLDER = "installed_older"  # Host has older -> Upgrade available
    INSTALLED_NEWER = "installed_newer"  # Host has newer -> Downgrade


@dataclass
class DebPackage:
    file_path: Path
    file_size_bytes: int
    package_name: str
    version: str
    architecture: str = "all"
    section: str = "utils"
    priority: str = "optional"
    installed_size_bytes: int = 0
    maintainer: str = ""
    homepage: str = ""
    depends: List[str] = field(default_factory=list)
    recommends: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    short_description: str = ""
    long_description: str = ""
    file_list: List[str] = field(default_factory=list)
    desktop_entry: Optional[str] = None
    installed_version: Optional[str] = None
    status: DebStatus = DebStatus.NOT_INSTALLED

    @property
    def description(self) -> str:
        return self.short_description

    @property
    def formatted_file_size(self) -> str:
        return self.format_bytes(self.file_size_bytes)

    @property
    def formatted_installed_size(self) -> str:
        return self.format_bytes(self.installed_size_bytes)

    @staticmethod
    def format_bytes(b: int) -> str:
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        elif b < 1024 * 1024 * 1024:
            return f"{b / (1024 * 1024):.1f} MB"
        else:
            return f"{b / (1024 * 1024 * 1024):.2f} GB"

    _format_bytes = format_bytes
