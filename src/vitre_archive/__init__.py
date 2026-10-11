# -*- coding: utf-8 -*-
"""
Vitre Archive Module (vitre-archive)
ZIP / RAR / TAR / 7Z / ISO arşiv yöneticisi.
"""

from src.vitre_archive.models import (
    ArchiveEntry,
    ArchiveInfo,
    detect_format,
    is_archive_path,
    format_label,
    format_size,
)
from src.vitre_archive.engine import (
    ArchiveError,
    ArchivePasswordError,
    is_password_error,
    is_archive_password_protected,
    list_archive,
    extract_archive,
    extract_here,
    extract_to_folder,
    create_archive,
    compress_to,
)
from src.vitre_archive.integration import (
    is_archive_file,
    open_archive,
    launch_manager,
    quick_compress,
    quick_extract_here,
    quick_extract_to_folder,
)
from src.vitre_archive.window import (
    ArchiveContentWidget,
    VitreArchiveWindow,
    ArchiveWindow,
    create_archive_widget,
)

__version__ = "1.0.0.202610"
__app_id__ = "vitre-archive"


__all__ = [
    "ArchiveEntry",
    "ArchiveInfo",
    "ArchiveError",
    "ArchivePasswordError",
    "is_password_error",
    "is_archive_password_protected",
    "detect_format",
    "is_archive_path",
    "is_archive_file",
    "format_label",
    "format_size",
    "list_archive",
    "extract_archive",
    "extract_here",
    "extract_to_folder",
    "create_archive",
    "compress_to",
    "open_archive",
    "launch_manager",
    "quick_compress",
    "quick_extract_here",
    "quick_extract_to_folder",
    "ArchiveContentWidget",
    "VitreArchiveWindow",
    "ArchiveWindow",
    "create_archive_widget",
]

