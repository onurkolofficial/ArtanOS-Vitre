# -*- coding: utf-8 -*-
"""
Vitre Archive - Architectural Constants & Configurations
Defines application identifiers, geometry limits, supported formats, and UI defaults.
"""

from pathlib import Path
from src.vitre_shell.core.i18n import _

APP_ID = "vitre-archive"
APP_TITLE = _("Archive Manager")
APP_VERSION = "1.0.0.202611"

# Window Geometry Metrics
DEFAULT_WIDTH = 940
DEFAULT_HEIGHT = 620
MIN_WIDTH = 680
MIN_HEIGHT = 440

# Primary Formats for Creation
PRIMARY_CREATE_FORMATS = ("zip", "tar.gz", "tar.xz", "tar.bz2", "7z", "tar", "rar", "iso")

# All Supported Archive Extensions for Opening / Inspecting
ARCHIVE_EXTENSIONS = {
    ".zip",
    ".rar",
    ".tar",
    ".tar.gz", ".tgz",
    ".tar.bz2", ".tbz2", ".tbz",
    ".tar.xz", ".txz",
    ".7z",
    ".gz",
    ".bz2",
    ".xz",
    ".iso",
}

# Single File Formats (gzip, bzip2, xz)
SINGLE_FILE_FORMATS = {"gz", "bz2", "xz"}

# Compression Levels
COMPRESSION_LEVELS = [
    (_("Fastest"), 1),
    (_("Normal"), 6),
    (_("Maximum"), 9),
]

