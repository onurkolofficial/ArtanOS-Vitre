# -*- coding: utf-8 -*-
"""
Vitre Notepad (vitre-notepad) - Standalone Entry Point
Modern, lightweight typography text editor and Markdown viewer.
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
from src.vitre_notepad.window import VitreNotepadWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Notepad - Text Editor & Markdown Viewer"))
    parser.add_argument("path", nargs="?", default=None, help=_("Text or Markdown file to open"))
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-notepad")
    app.setDesktopFileName("vitre-notepad.desktop")

    # i18n / theme setup
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language
        from src.vitre_shell.core.theme import Theme
        set_language(config.get("locale", "auto"))
        theme = Theme(config)
        theme.apply(app)
    except Exception:
        pass

    install_global_cursor_filter(app)

    target_path = Path(args.path).resolve() if args.path else None
    win = VitreNotepadWindow(initial_path=target_path)
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
