# -*- coding: utf-8 -*-
"""
Vitre Drivers (vitre-drivers) - Standalone Entry Point
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.window import VitreDriversWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Driver Manager"))
    parser.add_argument("--gpu-settings", action="store_true", help=_("Directly open graphics settings window"))
    parser.add_argument("--tray", action="store_true", help=_("Start in system tray with vendor logo (background)"))
    parser.add_argument("--cli", action="store_true", help=_("Print driver list to terminal"))
    args = parser.parse_args()

    if args.cli:
        from src.vitre_drivers.backend.driver_detector import DriverDetector
        d = DriverDetector()
        entries = d.detect_all(force=True)
        print(f"{_('Device'):<36} {_('Driver'):<16} {_('Status'):<16} {_('Package')}")
        print("-" * 90)
        for e in entries:
            print(f"{e.name[:36]:<36} {e.current_driver:<16} {e.status:<16} {e.package}")
        return 0

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-drivers")
    app.setDesktopFileName("vitre-drivers.desktop")

    # i18n / theme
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

    # Optional tray mode: create tray then window
    tray = None
    if args.tray:
        try:
            from src.vitre_drivers.tray.gpu_tray import create_tray_icon
            # need theme
            try:
                from src.vitre_shell.core.config import config as _cfg
                from src.vitre_shell.core.theme import Theme as _Theme
                _theme = _Theme(_cfg)
            except Exception:
                _theme = None
            tray = create_tray_icon(theme=_theme)
            if tray and not QSystemTrayIcon.isSystemTrayAvailable():
                print("[vitre-drivers] System tray not available, running window only.")
        except Exception as e:
            print(f"[vitre-drivers] tray init failed: {e}")

    win = VitreDriversWindow(start_gpu_settings=args.gpu_settings)
    win.show()

    # Keep tray reference alive
    if tray is not None:
        win._tray = tray  # prevent GC

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
