"""
Entry point for Vitre Screen Recorder & Saver (vitre-scsaver).
"""

import sys
import argparse
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from src.vitre_scsaver.capturer import screenshot_engine
from src.vitre_scsaver.hud_bar import ScsaverHudBar
from src.vitre_scsaver.overlay import AreaSelectionOverlay
from src.vitre_scsaver.window import ScsaverMainWindow


def main():
    parser = argparse.ArgumentParser(description="Vitre Screen Recorder & Screenshot Tool")
    parser.add_argument("--mode", choices=["window", "screenshot", "record"], default="window",
                        help="Operation mode: normal window, screenshot HUD, or video recording HUD")
    parser.add_argument("--hud", action="store_true",
                        help="Display top floating HUD bar immediately")
    parser.add_argument("--area", action="store_true",
                        help="Trigger area selection screenshot immediately")
    parser.add_argument("--fullscreen", action="store_true",
                        help="Trigger full screen screenshot immediately")

    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-scsaver")

    active_widget = None

    if args.area:
        overlay = AreaSelectionOverlay()
        overlay.area_selected.connect(lambda rect: (screenshot_engine.capture_area(rect), app.quit()))
        overlay.selection_cancelled.connect(app.quit)
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()
        active_widget = overlay

    elif args.fullscreen:
        # Small delay to ensure any transient windows close
        QTimer.singleShot(150, lambda: (screenshot_engine.capture_full_screen(), app.quit()))

    elif args.hud or args.mode in ("screenshot", "record"):
        hud_mode = ScsaverHudBar.MODE_RECORD if args.mode == "record" else ScsaverHudBar.MODE_SCREENSHOT
        hud = ScsaverHudBar(mode=hud_mode)
        hud.show_hud()
        active_widget = hud

    else:
        # Normal application window
        win = ScsaverMainWindow()
        win.show()
        active_widget = win

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
