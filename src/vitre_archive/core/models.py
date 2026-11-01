# -*- coding: utf-8 -*-
"""
Vitre Archive - Data Models & Format Registry
Supported formats: zip, rar, tar family, 7z, gzip, bzip2, xz, iso.
Provides clean dataclasses for archive entries and metadata summaries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from src.vitre_archive.core.constants import (
    ARCHIVE_EXTENSIONS,
    PRIMARY_CREATE_FORMATS,
    SINGLE_FILE_FORMATS,
)

#: Format metadata registry: id -> (label, default extension, writable, mime)
FORMAT_META = {
    "zip": ("ZIP", ".zip", True, "application/zip"),
    "tar": ("TAR", ".tar", True, "application/x-tar"),
    "tar.gz": ("TAR.GZ", ".tar.gz", True, "application/gzip"),
    "tar.bz2": ("TAR.BZ2", ".tar.bz2", True, "application/x-bzip2"),
    "tar.xz": ("TAR.XZ", ".tar.xz", True, "application/x-xz"),
    "7z": ("7Z", ".7z", True, "application/x-7z-compressed"),
    "rar": ("RAR", ".rar", True, "application/vnd.rar"),
    "gz": ("GZIP", ".gz", True, "application/gzip"),
    "bz2": ("BZIP2", ".bz2", True, "application/x-bzip2"),
    "xz": ("XZ", ".xz", True, "application/x-xz"),
    "iso": ("ISO", ".iso", True, "application/x-iso9660-image"),
}


@dataclass
class ArchiveEntry:
    """Represents a single file or directory inside an archive."""

    name: str
    size: int = 0
    compressed_size: int = 0
    modified: Optional[datetime] = None
    is_dir: bool = False

    @property
    def suffix(self) -> str:
        return Path(self.name).suffix.lower()

    @property
    def ratio(self) -> float:
        if self.size <= 0:
            return 0.0
        if self.compressed_size <= 0:
            return 0.0
        return max(0.0, 1.0 - (self.compressed_size / self.size))


@dataclass
class ArchiveInfo:
    """Summary of a listed archive."""

    path: Path
    format: str
    entries: List[ArchiveEntry] = field(default_factory=list)
    password_protected: bool = False

    @property
    def file_count(self) -> int:
        return sum(1 for e in self.entries if not e.is_dir)

    @property
    def dir_count(self) -> int:
        return sum(1 for e in self.entries if e.is_dir)

    @property
    def total_size(self) -> int:
        return sum(e.size for e in self.entries if not e.is_dir)

    @property
    def total_compressed(self) -> int:
        return sum(e.compressed_size for e in self.entries if not e.is_dir)


def _lower_name(path: Path | str) -> str:
    return str(path).lower()


def detect_format(path: Path | str) -> Optional[str]:
    """Detect archive format id from file path (e.g. 'zip', 'tar.gz')."""
    name = _lower_name(path)
    for compound in (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".tbz", ".txz"):
        if name.endswith(compound):
            if compound == ".tgz":
                return "tar.gz"
            if compound in (".tbz2", ".tbz"):
                return "tar.bz2"
            if compound == ".txz":
                return "tar.xz"
            return compound.lstrip(".")
    suffix = Path(name).suffix
    if not suffix:
        return None
    simple_map = {
        ".zip": "zip",
        ".rar": "rar",
        ".tar": "tar",
        ".7z": "7z",
        ".gz": "gz",
        ".bz2": "bz2",
        ".xz": "xz",
        ".iso": "iso",
    }
    return simple_map.get(suffix)


def is_archive_path(path: Path | str) -> bool:
    """Return whether the path has a supported archive extension."""
    try:
        p = Path(path)
    except Exception:
        return False
    if p.is_dir():
        return False
    name = p.name.lower()
    for ext in ARCHIVE_EXTENSIONS:
        if name.endswith(ext):
            return True
    return detect_format(p) is not None


def format_label(fmt: str) -> str:
    """User-facing uppercase label for format (e.g. 'ZIP', 'TAR.GZ')."""
    meta = FORMAT_META.get(fmt or "")
    return meta[0] if meta else (fmt or "?").upper()


def default_extension(fmt: str) -> str:
    """Default file extension for format (e.g. '.zip', '.tar.gz')."""
    meta = FORMAT_META.get(fmt or "")
    return meta[1] if meta else ".zip"


def suggest_archive_name(sources: list, fmt: str = "zip") -> str:
    """Suggest an appropriate archive filename based on source files."""
    ext = FORMAT_META.get(fmt, ("ZIP", ".zip", True, ""))[1]
    if not sources:
        return f"archive{ext}"
    first = Path(str(sources[0])).name or "archive"
    if len(sources) == 1:
        stem = Path(first).stem if Path(first).is_file() else first
        return f"{stem}{ext}"
    return f"{first}-archive{ext}"


def format_size(num: int) -> str:
    """Convert bytes to human-readable string (B, KB, MB, GB, TB)."""
    try:
        n = float(num)
    except Exception:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} TB"

