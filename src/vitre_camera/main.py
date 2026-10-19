# -*- coding: utf-8 -*-
"""
Vitre Camera (vitre-camera) - Standalone Entry Point
Modern System Camera Suite for Artan Linux (Vitre DE).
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
from src.vitre_camera.window import VitreCameraWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Camera - Photo and Video Suite"))
    parser.add_argument(
        "--mode",
        choices=["photo", "video"],
        default="photo",
        help=_("Initial camera mode (photo or video)")
    )
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-camera")
    app.setDesktopFileName("vitre-camera.desktop")

    # i18n & Theme setup
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language
        from src.vitre_shell.core.theme import Theme
        set_language(config.get("locale", "auto"))
        theme = Theme(config)
        theme.apply(app)
    except Exception:
        pass

    try:
        install_global_cursor_filter(app)
    except Exception:
        pass

    win = VitreCameraWindow()
    if args.mode and args.mode in ("photo", "video"):
        win.content_widget.controls_bar._set_mode(args.mode)
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
