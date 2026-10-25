# -*- coding: utf-8 -*-
"""Vitre Notepad Core Package"""

from .constants import (
    APP_ID, APP_TITLE, APP_VERSION,
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, DEFAULT_TAB_WIDTH,
    COMMON_FONT_SIZES, MARKDOWN_EXTENSIONS, CODE_EXTENSIONS, TEXT_EXTENSIONS,
    MAX_RECENT_FILES
)
from .text_utils import (
    count_words, count_lines, count_chars,
    estimate_reading_time_minutes, is_markdown_file,
    detect_file_encoding, format_cursor_pos, format_counts_summary
)

__all__ = [
    "APP_ID", "APP_TITLE", "APP_VERSION",
    "DEFAULT_WIDTH", "DEFAULT_HEIGHT", "MIN_WIDTH", "MIN_HEIGHT",
    "DEFAULT_FONT_FAMILY", "DEFAULT_FONT_SIZE", "DEFAULT_TAB_WIDTH",
    "COMMON_FONT_SIZES", "MARKDOWN_EXTENSIONS", "CODE_EXTENSIONS", "TEXT_EXTENSIONS",
    "MAX_RECENT_FILES",
    "count_words", "count_lines", "count_chars",
    "estimate_reading_time_minutes", "is_markdown_file",
    "detect_file_encoding", "format_cursor_pos", "format_counts_summary"
]
