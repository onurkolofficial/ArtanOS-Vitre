# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder (vitre-screcorder) - Standalone Entry Point

Launched by the desktop shell both as a normal panel (no arguments) and as a
transient action, e.g.:

    vitre-screcorder --mode screenshot
    vitre-screcorder --area
    vitrine-screcorder --mode record

The transient modes are keyboard-shortcut driven: the panel hides itself and
either takes the shot immediately or shows the area-selection overlay / HUD
bar. The overlay windows belong to this process too, so it must stay alive
until the capture finishes.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from src.vitre_shell.core.i18n import _
from src.vitre_screcorder.window import ScsaverMainWindow
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(
        description=_("Vitre Screen Recorder - Screenshot and Screen Recording"))
    parser.add_argument(
        "--mode",
        choices=["screenshot", "record"],
        default=None,
        help=_("Start directly in this mode (screenshot or record)")
    )
    parser.add_argument(
        "--area",
        action="store_true",
        help=_("Capture a selected area instead of the full screen")
    )
    parser.add_argument(
        "--delay",
        type=int,
        choices=[0, 3, 5],
        default=None,
        help=_("Seconds to wait before capturing (0, 3 or 5)")
    )
    parser.add_argument(
        "--window",
        action="store_true",
        help=_("Open in classic window mode instead of floating HUD bar")
    )
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-screcorder")
    app.setDesktopFileName("vitre-screcorder.desktop")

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

    if args.window:
        win = ScsaverMainWindow()
        cw = win.content_widget
        transient = args.mode is not None or args.area
        if not transient:
            win.show()
            return app.exec()

        if args.area:
            cw.radio_shot_area.setChecked(True)
        else:
            cw.radio_shot_full.setChecked(True)
        if args.delay is not None:
            {0: cw.radio_delay_0, 3: cw.radio_delay_3,
             5: cw.radio_delay_5}[args.delay].setChecked(True)
        win.show()

        def fire():
            if args.mode == "record":
                cw._on_action_record()
            else:
                cw._on_action_capture()

        QTimer.singleShot(250, fire)
        return app.exec()

    # Default modern UI: floating top-center HUD bar
    from src.vitre_screcorder.hud_bar import ScsaverHudBar

    target_mode = ScsaverHudBar.MODE_RECORD if args.mode == "record" else ScsaverHudBar.MODE_SCREENSHOT
    hud = ScsaverHudBar(mode=target_mode)
    hud.show_hud()

    if args.area:
        QTimer.singleShot(200, hud._trigger_area_selection)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())