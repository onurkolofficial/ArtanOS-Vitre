# -*- coding: utf-8 -*-
"""
Vitre Archive Module (vitre-archive)
High-performance native Artan OS archive manager powered by Vitre UI.
Supports ZIP, TAR, 7Z, RAR, GZ, BZ2, XZ, and ISO formats.
"""

from src.vitre_archive.core import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    ARCHIVE_EXTENSIONS,
    PRIMARY_CREATE_FORMATS,
    ArchiveEntry,
    ArchiveInfo,
    detect_format,
    is_archive_path,
    format_label,
    format_size,
    ArchiveError,
    ArchivePasswordError,
    is_password_error,
    is_archive_password_protected,
    list_archive,
    extract_archive,
    extract_entries,
    extract_single_entry,
    extract_here,
    extract_to_folder,
    create_archive,
    compress_to,
    add_to_archive,
    delete_from_archive,
    is_archive_file,
    open_archive,
    launch_manager,
    quick_compress,
    quick_extract_here,
    quick_extract_to_folder,
)
from src.vitre_archive.dialogs import (
    NewArchiveDialog,
    ArchiveProgressDialog,
    VitrePasswordDialog,
    VitreArchiveMessageBox,
    VitreFileDialog,
    VitreSystemDialogs,
)
from src.vitre_archive.app import VitreArchiveApp
from src.vitre_archive.window import (
    VitreArchiveWindow,
    ArchiveContentWidget,
    ArchiveMainView,
    create_archive_widget,
)

__version__ = APP_VERSION
__app_id__ = APP_ID

__all__ = [
    "VitreArchiveApp",
    "VitreArchiveWindow",
    "ArchiveContentWidget",
    "ArchiveMainView",
    "create_archive_widget",
    "NewArchiveDialog",
    "ArchiveProgressDialog",
    "VitrePasswordDialog",
    "VitreArchiveMessageBox",
    "VitreFileDialog",
    "VitreSystemDialogs",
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
    "ARCHIVE_EXTENSIONS",
    "PRIMARY_CREATE_FORMATS",
    "list_archive",
    "extract_archive",
    "extract_entries",
    "extract_single_entry",
    "extract_here",
    "extract_to_folder",
    "create_archive",
    "compress_to",
    "add_to_archive",
    "delete_from_archive",
    "open_archive",
    "launch_manager",
    "quick_compress",
    "quick_extract_here",
    "quick_extract_to_folder",
]
