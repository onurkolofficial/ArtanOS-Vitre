# -*- coding: utf-8 -*-
"""
Vitre Files - Core Subsystem
Business logic, file models, filesystem watcher, operations, and enumerations.
"""

from src.vitre_files.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
    MIN_WIDTH,
    MIN_HEIGHT,
    SortField,
    SortOrder,
    ViewMode,
    IconSize,
    STANDARD_FOLDER_KEYS,
    _EXT_INFO_MAP,
)
from src.vitre_files.core.services import (
    FileInfo,
    FileSystemService,
    get_standard_folder_display_name,
)
from src.vitre_files.core.operations import (
    FileClipboard,
    FileOperations,
    FileOpCancelledException,
    clipboard,
    ensure_default_user_folders,
)

__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "MIN_WIDTH",
    "MIN_HEIGHT",
    "SortField",
    "SortOrder",
    "ViewMode",
    "IconSize",
    "STANDARD_FOLDER_KEYS",
    "_EXT_INFO_MAP",
    "FileInfo",
    "FileSystemService",
    "get_standard_folder_display_name",
    "FileClipboard",
    "FileOperations",
    "FileOpCancelledException",
    "clipboard",
    "ensure_default_user_folders",
]

