# -*- coding: utf-8 -*-
"""
Vitre Notepad (vitre-notepad)
Lightweight, modern and elegant tabbed text editor with rich typography and Markdown support.
"""

from .window import VitreNotepadWindow, NotepadContentWidget, create_notepad_widget
from .document_page import DocumentPage
from .tab_bar import NotepadTabBar, NotepadTabItem

__version__ = "1.0.0.202610"

__all__ = [

    "VitreNotepadWindow",
    "NotepadContentWidget",
    "create_notepad_widget",
    "DocumentPage",
    "NotepadTabBar",
    "NotepadTabItem"
]
