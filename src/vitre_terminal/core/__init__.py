# -*- coding: utf-8 -*-
"""
Vitre Terminal - Core Subsystem
Contains constants, PTY session management, VT sequence parser and theme definitions.
"""

from .constants import (
    APP_ID, APP_TITLE, APP_VERSION,
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT, RESIZE_MARGIN,
    CursorShape, BellMode, WorkingDirMode,
    DEFAULT_CONFIG, DEFAULT_QUICK_COMMANDS, SHORTCUTS_MAP
)
from .pty_session import PtySession
from .vt_parser import (
    VtParser, TerminalBuffer, TerminalLine, TerminalChar
)
from .themes import (
    BUILTIN_THEMES, ThemeResolver
)

__all__ = [
    "APP_ID", "APP_TITLE", "APP_VERSION",
    "DEFAULT_WIDTH", "DEFAULT_HEIGHT", "MIN_WIDTH", "MIN_HEIGHT", "RESIZE_MARGIN",
    "CursorShape", "BellMode", "WorkingDirMode",
    "DEFAULT_CONFIG", "DEFAULT_QUICK_COMMANDS", "SHORTCUTS_MAP",
    "PtySession",
    "VtParser", "TerminalBuffer", "TerminalLine", "TerminalChar",
    "BUILTIN_THEMES", "ThemeResolver"
]
