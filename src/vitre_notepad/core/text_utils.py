# -*- coding: utf-8 -*-
"""
Vitre Notepad - Pure Text & Document Analysis Utilities
Pure Python string processing, metrics calculation, and file format detection.
"""

import re
from pathlib import Path
from typing import Union, Optional
from src.vitre_shell.core.i18n import _
from .constants import MARKDOWN_EXTENSIONS


def count_words(text: str) -> int:
    """Returns the total word count using unicode whitespace and punctuation splitting."""
    if not text:
        return 0
    words = re.findall(r"\b\w+\b", text)
    return len(words)


def count_lines(text: str) -> int:
    """Returns total line count (minimum 1 for any non-empty buffer)."""
    if not text:
        return 1
    return text.count("\n") + 1


def count_chars(text: str, include_spaces: bool = True, without_spaces: bool = False) -> int:
    """Returns character count with or without whitespace."""
    if not text:
        return 0
    if without_spaces or not include_spaces:
        return len(re.sub(r"\s+", "", text))
    return len(text)


def estimate_reading_time_minutes(text_or_words: Union[str, int], wpm: int = 200) -> int:
    """Estimates reading time in minutes (minimum 1 min for non-empty text)."""
    if isinstance(text_or_words, str):
        words = count_words(text_or_words)
    else:
        words = text_or_words
    if words <= 0:
        return 0
    return max(1, round(words / float(wpm)))


def is_markdown_file(path_or_name: Union[str, Path, None]) -> bool:
    """Determines whether a given path or filename represents a Markdown document."""
    if not path_or_name:
        return False
    suffix = Path(path_or_name).suffix.lower()
    return suffix in MARKDOWN_EXTENSIONS


def detect_file_encoding(file_path: Path) -> str:
    """Detects encoding by checking UTF-8 validity with fallback to Latin-1."""
    try:
        with open(file_path, "rb") as f:
            raw = f.read(4096)
        try:
            raw.decode("utf-8")
            return "UTF-8"
        except UnicodeDecodeError:
            return "ISO-8859-1"
    except Exception:
        return "UTF-8"


def format_cursor_pos(line: int, col: int) -> str:
    """Formats line and column position for status bar display."""
    return f"Ln {line}, Col {col}"


def format_counts_summary(words: int, chars: int, selected_chars: int = 0) -> str:
    """Formats word, char, and selection counts for the status bar."""
    base = f"{words} {_('words')}, {chars} {_('characters')}"
    if selected_chars > 0:
        base += f" ({selected_chars} {_('sel')})"
    return base


__all__ = [
    "count_words",
    "count_lines",
    "count_chars",
    "estimate_reading_time_minutes",
    "is_markdown_file",
    "detect_file_encoding",
    "format_cursor_pos",
    "format_counts_summary",
]
