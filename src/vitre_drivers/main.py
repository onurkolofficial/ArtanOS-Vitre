# -*- coding: utf-8 -*-
"""
Vitre Drivers (vitre-drivers) - Standalone Entry Point & Lifecycle Application
Unified driver manager adhering to Vitre UI & ArtanOS Application Architecture.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QSystemTrayIcon
from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.application import VitreApplication
from src.vitre_drivers.views.main_window import VitreDriversWindow


class VitreDriversApp(VitreApplication):
    """
    Vitre Drivers Application Manager.
    Manages single-instance lifecycle, theme propagation, and CLI arguments.
    """
    def __init__(self, parent=None):
        super().__init__(
            app_id="vitre-drivers",
            app_title=_("Driver Manager"),
            icon="driver",
            version="1.0.0.202612",
            single_instance=True,
            parent=parent,
        )
        self.window: VitreDriversWindow = None
        self._tray = None

    def on_init(self) -> None:
        """Invoked during early initialization."""
        pass

    def on_start(self) -> None:
        """Constructs primary window and launches user interface."""
        args = self.parsed_args
        start_gpu_settings = bool(getattr(args, "gpu_settings", False))
        start_tray = bool(getattr(args, "tray", False))

        # Optional tray icon
        if start_tray:
            try:
                from src.vitre_drivers.tray.gpu_tray import create_tray_icon
                self._tray = create_tray_icon()
                if self._tray and not QSystemTrayIcon.isSystemTrayAvailable():
                    print("[vitre-drivers] System tray not available, running window only.")
            except Exception as e:
                print(f"[vitre-drivers] Tray init failed: {e}")

        self.window = VitreDriversWindow(start_gpu_settings=start_gpu_settings)
        self.set_main_window(self.window)
        self.window.show()

    def on_new_instance_invoked(self, argv: list, cwd: str) -> None:
        """Brings existing window to front when another instance is launched."""
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Driver Manager"))
    parser.add_argument("--gpu-settings", action="store_true", help=_("Directly open graphics settings window"))
    parser.add_argument("--tray", action="store_true", help=_("Start in system tray with vendor logo (background)"))
    parser.add_argument("--cli", action="store_true", help=_("Print driver list to terminal"))

    # If --cli, run headless scan
    if "--cli" in sys.argv:
        from src.vitre_drivers.core.driver_detector import DriverDetector
        d = DriverDetector()
        entries = d.detect_all(force=True)
        print(f"{_('Device'):<36} {_('Driver'):<16} {_('Status'):<16} {_('Package')}")
        print("-" * 90)
        for e in entries:
            print(f"{e.name[:36]:<36} {e.current_driver:<16} {e.status:<16} {e.package}")
        return 0

    return VitreDriversApp.launch(argv=sys.argv)


if __name__ == "__main__":
    sys.exit(main())
