# -*- coding: utf-8 -*-
"""
Vitre Clock (vitre-clock) - Standalone Entry Point
Modern System Clock, Alarms, Stopwatch, and Countdown Timer for Artan Linux (Vitre DE).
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
from src.vitre_clock.window import VitreClockWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Clock - World Clock, Alarms, Stopwatch, and Timer"))
    parser.add_argument(
        "--tab",
        choices=["clock", "alarm", "stopwatch", "timer"],
        default="clock",
        help=_("Initial tab to display")
    )
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-clock")
    app.setDesktopFileName("vitre-clock.desktop")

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

    win = VitreClockWindow()
    if args.tab:
        win.content_widget.set_tab(args.tab)
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
