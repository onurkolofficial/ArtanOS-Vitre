# -*- coding: utf-8 -*-
"""
Vitre Notepad - Document Data Model
Encapsulates an open document's metadata, path, modified state, and cursor positions.
"""

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from src.vitre_notepad.core.text_utils import is_markdown_file


@dataclass
class DocumentItem:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    path: Optional[Path] = None
    title: str = "Untitled.txt"
    is_modified: bool = False
    is_markdown: bool = False
    encoding: str = "UTF-8"
    cursor_line: int = 1
    cursor_col: int = 1
    word_count: int = 0
    char_count: int = 0
    zoom_level: int = 0

    def __post_init__(self):
        if self.path is not None:
            self.path = Path(self.path).resolve()
            self.title = self.path.name
            self.is_markdown = is_markdown_file(self.path)

    @property
    def is_untitled(self) -> bool:
        """Returns True if the document has not yet been saved to disk."""
        return self.path is None

    def touch(self):
        """Marks the document as modified."""
        self.is_modified = True

    @property
    def display_title(self) -> str:
        """Returns tab display title prefixed with '*' if modified."""
        prefix = "* " if self.is_modified else ""
        return f"{prefix}{self.title}"

    @property
    def file_name(self) -> str:
        """Returns current file name or title."""
        return self.path.name if self.path else self.title

    def mark_saved(self, path: Path):
        """Updates document state after a successful save operation."""
        self.path = Path(path).resolve()
        self.title = self.path.name
        self.is_modified = False
        self.is_markdown = is_markdown_file(self.path)


__all__ = ["DocumentItem"]
