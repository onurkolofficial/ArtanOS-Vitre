# -*- coding: utf-8 -*-
"""
Artan Vitre Files - Official Native File Manager
Hardware-accelerated frosted glass multi-tab file manager for Artan Linux (Vitre DE).
"""

from src.vitre_files.core.constants import APP_ID, APP_TITLE, APP_VERSION
from src.vitre_files.core.services import FileInfo, FileSystemService, get_standard_folder_display_name
from src.vitre_files.core.operations import FileOperations, clipboard, ensure_default_user_folders
from src.vitre_files.views.main_view import FilesMainView, FilesContentWidget
from src.vitre_files.views.settings_view import FilesSettingsView
from src.vitre_files.window import VitreFilesWindow, create_files_widget
from src.vitre_files.app import VitreFilesApp

__version__ = APP_VERSION

__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "__version__",
    "VitreFilesApp",
    "VitreFilesWindow",
    "create_files_widget",
    "FilesMainView",
    "FilesContentWidget",
    "FilesSettingsView",
    "FileInfo",
    "FileSystemService",
    "get_standard_folder_display_name",
    "FileOperations",
    "clipboard",
    "ensure_default_user_folders",
]
