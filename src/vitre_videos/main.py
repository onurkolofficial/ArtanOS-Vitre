# -*- coding: utf-8 -*-
"""
Vitre Videos (vitre-videos) - Standalone Entry Point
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
from src.vitre_videos.window import VitreVideosWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Videos - Video Player & Media Library"))
    parser.add_argument("path", nargs="?", default=None, help=_("Video file or directory to open"))
    parser.add_argument("--fullscreen", action="store_true", help=_("Start directly in fullscreen mode"))
    parser.add_argument("--as-admin", "--admin", dest="as_admin", action="store_true", default=False)
    args, _extra = parser.parse_known_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-videos")
    app.setDesktopFileName("vitre-videos.desktop")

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

    target_path = Path(str(args.path).strip("'\"")).resolve() if args.path else None
    win = VitreVideosWindow(initial_path=target_path)

    if args.fullscreen:
        win.show()
        win._toggle_fullscreen()
    else:
        win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
