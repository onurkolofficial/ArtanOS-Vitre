# -*- coding: utf-8 -*-
"""
Vitre Notepad (vitre-notepad)
Lightweight, modern and elegant tabbed text editor with rich typography and Markdown support.
"""

from .core.constants import APP_ID, APP_TITLE, APP_VERSION
from .window import VitreNotepadWindow, NotepadContentWidget, create_notepad_widget
from .views.main_view import NotepadMainView
from .controllers.notepad_controller import NotepadController
from .app import VitreNotepadApp
from .layouts.document_page import DocumentPage
from .layouts.tab_bar import NotepadTabBar, NotepadTabItem
from .layouts.editor import NotepadEditor
from .layouts.toolbar import NotepadToolbar
from .layouts.status_bar import NotepadStatusBar
from .layouts.find_replace import FindReplaceBar

__version__ = APP_VERSION

__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "VitreNotepadWindow",
    "NotepadContentWidget",
    "NotepadMainView",
    "NotepadController",
    "VitreNotepadApp",
    "create_notepad_widget",
    "DocumentPage",
    "NotepadTabBar",
    "NotepadTabItem",
    "NotepadEditor",
    "NotepadToolbar",
    "NotepadStatusBar",
    "FindReplaceBar",
]
