# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Package Data Model
Represents parsed Debian (.deb) package metadata, dependencies, file listings, and status.
"""

from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from src.vitre_debinstaller.core.constants import DebStatus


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

    def to_dict(self) -> Dict[str, Any]:
        """Serializes package metadata to dictionary."""
        return {
            "file_path": str(self.file_path),
            "file_size_bytes": self.file_size_bytes,
            "package_name": self.package_name,
            "version": self.version,
            "architecture": self.architecture,
            "section": self.section,
            "priority": self.priority,
            "installed_size_bytes": self.installed_size_bytes,
            "maintainer": self.maintainer,
            "homepage": self.homepage,
            "depends": list(self.depends),
            "recommends": list(self.recommends),
            "conflicts": list(self.conflicts),
            "short_description": self.short_description,
            "long_description": self.long_description,
            "file_list": list(self.file_list),
            "desktop_entry": self.desktop_entry,
            "installed_version": self.installed_version,
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DebPackage":
        """Reconstructs package instance from dictionary."""
        status_raw = data.get("status", DebStatus.NOT_INSTALLED.value)
        try:
            status = DebStatus(status_raw)
        except Exception:
            status = DebStatus.NOT_INSTALLED

        return cls(
            file_path=Path(data.get("file_path", "")),
            file_size_bytes=int(data.get("file_size_bytes", 0)),
            package_name=str(data.get("package_name", "")),
            version=str(data.get("version", "1.0.0")),
            architecture=str(data.get("architecture", "all")),
            section=str(data.get("section", "utils")),
            priority=str(data.get("priority", "optional")),
            installed_size_bytes=int(data.get("installed_size_bytes", 0)),
            maintainer=str(data.get("maintainer", "")),
            homepage=str(data.get("homepage", "")),
            depends=list(data.get("depends", [])),
            recommends=list(data.get("recommends", [])),
            conflicts=list(data.get("conflicts", [])),
            short_description=str(data.get("short_description", "")),
            long_description=str(data.get("long_description", "")),
            file_list=list(data.get("file_list", [])),
            desktop_entry=data.get("desktop_entry"),
            installed_version=data.get("installed_version"),
            status=status,
        )
