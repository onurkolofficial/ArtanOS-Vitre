# -*- coding: utf-8 -*-
"""
Vitre Calculator (vitre-calculator) - Standalone Entry Point
Modern Frosted Acrylic Calculator for Artan Linux (Vitre DE).
Supports Normal (Standard) and Gelişmiş (Scientific/Advanced) calculation modes.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _
from src.vitre_calculator.window import VitreCalculatorWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Calculator - Standard & Scientific Calculator"))
    parser.add_argument("--mode", choices=["normal", "advanced"], default=None, help=_("Initial calculation mode"))
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-calculator")
    app.setDesktopFileName("vitre-calculator.desktop")

    # i18n / theme setup
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.i18n import set_language
        from src.vitre_shell.theme import Theme
        set_language(config.get("locale", "auto"))
        theme = Theme(config)
        theme.apply(app)
    except Exception:
        pass

    install_global_cursor_filter(app)

    win = VitreCalculatorWindow()
    if args.mode:
        win.content_widget.set_mode(args.mode)
    win.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
