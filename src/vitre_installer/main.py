#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ArtanOS Frosted-Vitre UI System Installer Entry Point (src/vitre_installer/main.py)
- In pure Install Mode (--install-session / artan.mode=install): warms up the
  SharedBlurProvider cache with wallpaper_3.jpg and opens VitreInstallerWindow.
- In Live Desktop Mode (launched from desktop shortcut or launcher while
  vitre-shell is running): asks for confirmation to restart the session into
  dedicated Install Mode (closing all desktop panels and open applications).
"""

import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QDialog

from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_installer.core.engine import InstallerBackend, is_pure_install_mode
from src.vitre_installer.views.backdrop import InstallerBackdrop
from src.vitre_installer.views.confirm_dialog import InstallModeConfirmDialog
from src.vitre_installer.window import VitreInstallerWindow


def _is_vitre_shell_running() -> bool:
    """Returns True if the live desktop shell (vitre_shell/main.py) is active."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        res = subprocess.run(["pgrep", "-f", "vitre_shell/main.py"], capture_output=True)
        return res.returncode == 0
    except Exception:
        return False


def prompt_reboot_to_install_mode(parent=None) -> bool:
    """
    Displays the confirmation prompt to transition from the Live Desktop into
    dedicated Install Mode, and triggers the session transition if accepted.
    """
    dlg = InstallModeConfirmDialog(parent=parent)
    if dlg.exec() == QDialog.Accepted:
        InstallerBackend.restart_session_in_install_mode()
        return True
    return False


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-installer")
    # An empty display name keeps Qt Wayland from appending " — Install ArtanOS"
    # to every window title. The wizard's header bar already shows its own
    # title, and the InstallerBackdrop relies on its exact "Vitre Desktop"
    # title for arvit to treat it as the desktop surface.
    app.setApplicationDisplayName("")
    if hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName("vitre-installer")

    args = set(sys.argv[1:])
    force_install_session = ("--install-session" in args) or ("--direct" in args) or is_pure_install_mode()
    simulate_mode = ("--simulate" in args) or (not sys.platform.startswith("linux"))

    # Warm up SharedBlurProvider with wallpaper_3.jpg so FrostedGlassMixin renders
    # crisp acrylic glass even when vitre-shell is not running.
    try:
        SharedBlurProvider.ensure_wallpaper_blur_cache()
    except Exception:
        pass

    # If launched from inside the running Live Desktop without --install-session,
    # show the confirmation dialog to transition into pure Install Mode.
    if not force_install_session and not ("--simulate" in args) and _is_vitre_shell_running():
        prompt_reboot_to_install_mode()
        return 0

    # In pure Install Mode there is no vitre-shell to paint the wallpaper, so
    # the installer draws its own full-screen backdrop instead of relying on an
    # external swaybg (which may be missing on minimal install media).
    backdrop = None
    if force_install_session and not simulate_mode:
        try:
            backdrop = InstallerBackdrop()
            backdrop.showFullScreen()
        except Exception:
            backdrop = None

    win = VitreInstallerWindow(simulate=simulate_mode)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
