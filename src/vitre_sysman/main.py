# -*- coding: utf-8 -*-
"""
Vitre System Manager (vitre-sysman) - Standalone Entry Point
"""

import sys
import os
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_sysman.window import VitreSysmanWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-sysman")
    app.setDesktopFileName("vitre-sysman.desktop")

    install_global_cursor_filter(app)

    win = VitreSysmanWindow()
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
