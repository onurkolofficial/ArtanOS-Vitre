# -*- coding: utf-8 -*-
"""
Vitre Quickstart (vitre-quickstart) - Standalone Entry Point
Interactive system guide, onboarding tour, keyboard shortcuts, and help application for Artan Linux.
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
from src.vitre_quickstart.window import VitreQuickstartWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Artan System Guide & Help") + " - Vitre Quickstart")
    parser.add_argument("--category", "--topic", dest="category", choices=["welcome", "tour", "apps", "shortcuts", "customization", "faq"], help=_("Jump directly to specific guide category"))
    parser.add_argument("--shortcuts", action="store_true", help=_("Jump directly to keyboard shortcuts"))
    parser.add_argument("--apps", action="store_true", help=_("Jump directly to applications showcase"))
    parser.add_argument("--tour", action="store_true", help=_("Jump directly to desktop tour"))
    parser.add_argument("--faq", "--diagnostics", dest="faq", action="store_true", help=_("Jump directly to FAQ and diagnostics"))
    parser.add_argument("--search", type=str, help=_("Open with predefined search query"))
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-quickstart")
    app.setDesktopFileName("vitre-quickstart.desktop")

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

    target_cat = args.category
    if args.shortcuts:
        target_cat = "shortcuts"
    elif args.apps:
        target_cat = "apps"
    elif args.tour:
        target_cat = "tour"
    elif args.faq:
        target_cat = "faq"

    win = VitreQuickstartWindow(start_topic=target_cat or "welcome")
    if args.search:
        win.search_input.setText(args.search)

    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
