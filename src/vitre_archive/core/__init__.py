# -*- coding: utf-8 -*-
"""
Vitre Archive - Core Architecture Package
"""

from .constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
    MIN_WIDTH,
    MIN_HEIGHT,
    PRIMARY_CREATE_FORMATS,
    ARCHIVE_EXTENSIONS,
    SINGLE_FILE_FORMATS,
)
from .models import (
    ArchiveEntry,
    ArchiveInfo,
    detect_format,
    is_archive_path,
    format_label,
    default_extension,
    suggest_archive_name,
    format_size,
)
from .engine import (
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
)
from .integration import (
    is_archive_file,
    open_archive,
    launch_manager,
    quick_compress,
    quick_extract_here,
    quick_extract_to_folder,
)

__all__ = [
    # Constants
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "MIN_WIDTH",
    "MIN_HEIGHT",
    "PRIMARY_CREATE_FORMATS",
    "ARCHIVE_EXTENSIONS",
    "SINGLE_FILE_FORMATS",
    # Models
    "ArchiveEntry",
    "ArchiveInfo",
    "detect_format",
    "is_archive_path",
    "format_label",
    "default_extension",
    "suggest_archive_name",
    "format_size",
    # Engine
    "ArchiveError",
    "ArchivePasswordError",
    "is_password_error",
    "is_archive_password_protected",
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
    # Integration
    "is_archive_file",
    "open_archive",
    "launch_manager",
    "quick_compress",
    "quick_extract_here",
    "quick_extract_to_folder",
]
