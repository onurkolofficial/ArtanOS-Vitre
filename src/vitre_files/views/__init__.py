# -*- coding: utf-8 -*-
"""
Vitre Files - Views Subsystem
Main file browser view and inline application settings view.
"""

from src.vitre_files.views.main_view import FilesMainView, FilesContentWidget
from src.vitre_files.views.settings_view import FilesSettingsView

__all__ = [
    "FilesMainView",
    "FilesContentWidget",
    "FilesSettingsView",
]

