# -*- coding: utf-8 -*-
"""
Vitre Notepad UI Widgets
"""

from .editor import NotepadEditor
from .status_bar import NotepadStatusBar
from .find_replace import FindReplaceBar
from .markdown_preview import MarkdownPreviewWidget
from .document_page import DocumentPage
from .tab_bar import NotepadTabBar, NotepadTabItem
from .toolbar import NotepadToolbar

__all__ = [
    "NotepadEditor",
    "NotepadStatusBar",
    "FindReplaceBar",
    "MarkdownPreviewWidget",
    "DocumentPage",
    "NotepadTabBar",
    "NotepadTabItem",
    "NotepadToolbar",
]
