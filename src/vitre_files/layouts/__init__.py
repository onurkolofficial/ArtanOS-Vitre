# -*- coding: utf-8 -*-
"""
Vitre Files - Specialized Layouts & UI Components
Tab bar, sidebar navigation, toolbar, file grid and list views.
"""

from src.vitre_files.layouts.tab_bar import FilesTabBar, FilesTabItem
from src.vitre_files.layouts.sidebar import PlacesSidebar, SidebarNavButton
from src.vitre_files.layouts.toolbar import FilesToolbar
from src.vitre_files.layouts.file_views import (
    InlineRenameEdit,
    FileGridCard,
    FilesGridView,
    FilesListView,
)

__all__ = [
    "FilesTabBar",
    "FilesTabItem",
    "PlacesSidebar",
    "SidebarNavButton",
    "FilesToolbar",
    "InlineRenameEdit",
    "FileGridCard",
    "FilesGridView",
    "FilesListView",
]

