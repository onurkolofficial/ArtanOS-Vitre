# -*- coding: utf-8 -*-
"""
Vitre Package Installer (vitre-debinstaller) - Standalone Entry Point
Graphical .deb package installer for Artan Linux (Vitre Desktop Environment).
Supports direct CLI invocations, file manager double-click associations, and drag & drop.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.core.i18n import _
from src.vitre_debinstaller.window import DebInstallerWindow


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Package Installer - Graphical .deb Installer"))
    parser.add_argument(
        "file",
        nargs="?",
        default=None,
        help=_("Path to .deb package file to inspect and install")
    )
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-debinstaller")
    app.setDesktopFileName("vitre-debinstaller.desktop")

    # Set up localization & theme
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language
        from src.vitre_shell.core.theme import Theme
        set_language(config.get("locale", "auto"))
        theme = Theme(config)
        theme.apply(app)
    except Exception:
        pass

    target_path = None
    if args.file:
        clean_file = args.file.strip()
        # Clean quotes and file:// URI prefix if any
        if clean_file.startswith("file://"):
            clean_file = clean_file[7:]
        p = Path(clean_file)
        if p.exists() and p.is_file():
            target_path = p

    win = DebInstallerWindow(initial_deb_path=target_path)
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
