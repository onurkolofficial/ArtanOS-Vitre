# -*- coding: utf-8 -*-
"""
Vitre Notepad - Main Application Controller (ViewModel)
Orchestrates tab management, file operations, recent files tracking,
and document lifecycle completely decoupled from the UI.
"""

from pathlib import Path
from typing import Dict, List, Optional, Union
from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_notepad.core.constants import APP_TITLE
from src.vitre_notepad.data.models.document_item import DocumentItem
from src.vitre_notepad.data.storage.recent_storage import RecentStorage
from src.vitre_notepad.data.storage.editor_settings import EditorSettings


class NotepadController(QObject):
    """
    Main controller for Vitre Notepad coordinating document tabs,
    persistence, and window synchronization.
    """
    tab_opened = Signal(DocumentItem)
    tab_closed = Signal(str)                     # tab_id
    tab_switched = Signal(str)                   # tab_id
    tab_count_changed = Signal(int)              # count
    document_modified = Signal(str, bool)        # tab_id, is_modified
    document_saved = Signal(str, Path)           # tab_id, path
    document_title_changed = Signal(str, str)    # tab_id, title
    title_changed = Signal(str, str, bool)       # (app_title, file_name, is_modified)

    def __init__(self, parent=None, recent_storage: Optional[RecentStorage] = None, settings: Optional[EditorSettings] = None):
        super().__init__(parent)
        self.recent_storage = recent_storage or RecentStorage.instance()
        self.settings = settings or EditorSettings()

        self._documents: Dict[str, DocumentItem] = {}
        self._tab_order: List[str] = []
        self._active_tab_id: Optional[str] = None
        self._untitled_counter: int = 0

    @property
    def active_tab_id(self) -> Optional[str]:
        return self._active_tab_id

    @property
    def active_document(self) -> Optional[DocumentItem]:
        if self._active_tab_id and self._active_tab_id in self._documents:
            return self._documents[self._active_tab_id]
        return None

    @property
    def current_document(self) -> Optional[DocumentItem]:
        """Convenience alias for active_document."""
        return self.active_document

    @property
    def current_index(self) -> int:
        """Returns 0-based index of the currently active tab."""
        if self._active_tab_id and self._active_tab_id in self._tab_order:
            return self._tab_order.index(self._active_tab_id)
        return -1

    @property
    def tab_count(self) -> int:
        return len(self._tab_order)

    @property
    def all_documents(self) -> List[DocumentItem]:
        return [self._documents[tid] for tid in self._tab_order if tid in self._documents]

    def get_document(self, tab_id: str) -> Optional[DocumentItem]:
        return self._documents.get(tab_id)

    def new_document(self, title: Optional[str] = None) -> DocumentItem:
        """Creates a new empty document tab."""
        self._untitled_counter += 1
        if title is None:
            if self._untitled_counter == 1:
                title = f"{_('Untitled')}.txt"
            else:
                title = f"{_('Untitled')}-{self._untitled_counter}.txt"

        doc = DocumentItem(title=title)
        self._documents[doc.id] = doc
        self._tab_order.append(doc.id)

        self.tab_opened.emit(doc)
        self.tab_count_changed.emit(len(self._tab_order))
        self.set_active_tab(doc.id)
        return doc

    def open_file(self, path: Path) -> DocumentItem:
        """Opens a file or switches to it if already open."""
        resolved = Path(path).resolve()

        # Check if already open
        for doc in self._documents.values():
            if doc.path and doc.path.resolve() == resolved:
                self.set_active_tab(doc.id)
                return doc

        doc = DocumentItem(path=resolved)
        self._documents[doc.id] = doc
        self._tab_order.append(doc.id)

        self.recent_storage.add_file(resolved)

        self.tab_opened.emit(doc)
        self.tab_count_changed.emit(len(self._tab_order))
        self.set_active_tab(doc.id)
        return doc

    def mark_saved(self, tab_id: str, path: Path):
        """Marks a document saved to disk with the target path."""
        doc = self.get_document(tab_id)
        if not doc:
            return

        doc.mark_saved(path)
        self.recent_storage.add_file(path)

        self.document_saved.emit(tab_id, path)
        self.document_modified.emit(tab_id, False)
        self.document_title_changed.emit(tab_id, doc.title)

        if tab_id == self._active_tab_id:
            self.title_changed.emit(APP_TITLE, doc.file_name, False)

    def set_modified(self, tab_id: str, is_modified: bool):
        """Updates the modified status of a document."""
        doc = self.get_document(tab_id)
        if not doc or doc.is_modified == is_modified:
            return

        doc.is_modified = is_modified
        self.document_modified.emit(tab_id, is_modified)

        if tab_id == self._active_tab_id:
            self.title_changed.emit(APP_TITLE, doc.file_name, is_modified)

    def set_active_tab(self, tab_id_or_index: Union[str, int]):
        """Switches the active tab and emits state signals."""
        if isinstance(tab_id_or_index, int):
            if 0 <= tab_id_or_index < len(self._tab_order):
                tab_id = self._tab_order[tab_id_or_index]
            else:
                return
        else:
            tab_id = tab_id_or_index

        if tab_id not in self._documents:
            return

        self._active_tab_id = tab_id
        doc = self._documents[tab_id]

        self.tab_switched.emit(tab_id)
        self.title_changed.emit(APP_TITLE, doc.file_name, doc.is_modified)

    def select_document(self, tab_id_or_index: Union[str, int]):
        """Convenience alias for set_active_tab."""
        self.set_active_tab(tab_id_or_index)

    def close_tab(self, tab_id: str) -> bool:
        """Closes the specified document tab. If last tab, creates a fresh untitled one."""
        if tab_id not in self._documents:
            return False

        idx = self._tab_order.index(tab_id)
        self._tab_order.remove(tab_id)
        del self._documents[tab_id]

        self.tab_closed.emit(tab_id)
        self.tab_count_changed.emit(len(self._tab_order))

        if self._active_tab_id == tab_id:
            if self._tab_order:
                # Switch to nearest remaining tab
                next_idx = min(idx, len(self._tab_order) - 1)
                self.set_active_tab(self._tab_order[next_idx])
            else:
                self._active_tab_id = None
                self.new_document()

        return True

    def close_document(self, tab_id_or_index: Union[str, int]) -> bool:
        """Closes tab by ID or numeric index."""
        if isinstance(tab_id_or_index, int):
            if 0 <= tab_id_or_index < len(self._tab_order):
                return self.close_tab(self._tab_order[tab_id_or_index])
            return False
        return self.close_tab(tab_id_or_index)

    def next_tab(self):
        """Switches to the next sequential tab in order."""
        if len(self._tab_order) <= 1 or not self._active_tab_id:
            return
        idx = self._tab_order.index(self._active_tab_id)
        next_idx = (idx + 1) % len(self._tab_order)
        self.set_active_tab(self._tab_order[next_idx])

    def prev_tab(self):
        """Switches to the previous sequential tab in order."""
        if len(self._tab_order) <= 1 or not self._active_tab_id:
            return
        idx = self._tab_order.index(self._active_tab_id)
        prev_idx = (idx - 1) % len(self._tab_order)
        self.set_active_tab(self._tab_order[prev_idx])

    def next_document(self):
        """Alias for next_tab."""
        self.next_tab()

    def prev_document(self):
        """Alias for prev_tab."""
        self.prev_tab()

    def update_cursor_metrics(self, tab_id: str, line: int, col: int, words: int, chars: int):
        """Updates live cursor and text metric indicators."""
        doc = self.get_document(tab_id)
        if doc:
            doc.cursor_line = line
            doc.cursor_col = col
            doc.word_count = words
            doc.char_count = chars


__all__ = ["NotepadController"]
