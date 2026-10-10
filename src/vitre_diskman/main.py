# -*- coding: utf-8 -*-
"""
Vitre Disk Manager (vitre-diskman) - Standalone Entry Point
"""

import sys
import os
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_diskman.window import VitreDiskmanWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-diskman")
    app.setDesktopFileName("vitre-diskman.desktop")

    install_global_cursor_filter(app)

    win = VitreDiskmanWindow()
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
