# -*- coding: utf-8 -*-
"""
Vitre Mail (vitre-mail) - Standalone Entry Point
Modern native email client supporting Outlook, Gmail, Hotmail, Work, School and custom IMAP/SMTP accounts.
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
from src.vitre_mail.window import VitreMailWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Mail - Native Email Client"))
    parser.add_argument("--background", "--tray", action="store_true", help=_("Start minimized to system tray"))
    parser.add_argument("--compose", action="store_true", help=_("Open directly in compose mode"))
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-mail")
    app.setDesktopFileName("vitre-mail.desktop")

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

    install_global_cursor_filter(app)

    start_in_tray = bool(args.background or getattr(args, "tray", False))
    win = VitreMailWindow(start_in_tray=start_in_tray)

    if args.compose:
        win.show()
        win.content_widget.open_compose()
    elif not start_in_tray:
        win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
