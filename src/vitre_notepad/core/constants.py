# -*- coding: utf-8 -*-
"""
Vitre Notepad - Architectural Constants & Configurations
Defines application identifiers, geometry limits, supported formats, and typography defaults.
"""

from pathlib import Path
from src.vitre_shell.core.i18n import _

APP_ID = "vitre-notepad"
APP_TITLE = _("Notepad")
APP_VERSION = "1.0.0.202612"

# Window Geometry Metrics
DEFAULT_WIDTH = 900
DEFAULT_HEIGHT = 640
MIN_WIDTH = 540
MIN_HEIGHT = 380

# Typography Defaults
DEFAULT_FONT_FAMILY = "Inter"
DEFAULT_FONT_SIZE = 12
DEFAULT_TAB_WIDTH = 4

COMMON_FONT_SIZES = [8, 9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]

# Supported File Extensions
MARKDOWN_EXTENSIONS = {".md", ".markdown", ".mdown", ".mkd", ".mdwn"}
CODE_EXTENSIONS = {
    ".py", ".json", ".html", ".htm", ".css", ".js", ".ts",
    ".sh", ".bash", ".xml", ".yaml", ".yml", ".ini", ".conf",
    ".c", ".cpp", ".h", ".rs", ".go", ".sql"
}
TEXT_EXTENSIONS = {".txt", ".text", ".log"} | MARKDOWN_EXTENSIONS | CODE_EXTENSIONS

# Max recent files count
MAX_RECENT_FILES = 20
