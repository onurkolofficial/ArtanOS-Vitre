"""
Vitre Desktop Environment - Standalone Login Greeter Application
Runs at system boot as the display manager / login greeter.
Authenticates user with PAM and launches the Artan Linux desktop session.
"""

import sys
import os
import subprocess
import shutil
import logging
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMainWindow
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QGuiApplication

from src.vitre_shell.views.lock_screen import LockScreenOverlay
from src.vitre_shell.services.auth_service import auth_service
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.i18n import _, subscribe

logger = logging.getLogger("Vitre.Greeter")


class VitreGreeter(QMainWindow):
    """Standalone Login Window for Artan Linux (Vitre Desktop)."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Artan Linux - {_('Login')}")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)

        self.theme = Theme(config)
        self.lock_screen = LockScreenOverlay(theme=self.theme, parent=self)
        self.setCentralWidget(self.lock_screen)
        self.lock_screen.unlocked.connect(self._on_login_success)
        subscribe(self._on_language_changed)

    def _on_language_changed(self, lang_code=None):
        self.setWindowTitle(f"Artan Linux - {_('Login')}")

        screen = QGuiApplication.primaryScreen() or QApplication.primaryScreen()
        if screen:
            self.resize(screen.size())
        else:
            self.resize(1280, 800)

        self.lock_screen.show_lock()

    def _on_login_success(self, username: str):
        """Launches the user's desktop session upon successful authentication."""
        logger.info(f"User '{username}' logged in successfully. Launching Artan Linux session...")
        
        # Setup session environment
        os.environ["USER"] = username
        os.environ["LOGNAME"] = username
        
        # User home directory
        users = auth_service.get_system_users()
        user_home = str(Path.home())
        for u in users:
            if u["username"] == username:
                user_home = u.get("home", str(Path.home()))
                break
        os.environ["HOME"] = user_home

        # Path to vitre-session
        session_cmd = None
        for cand in [
            "/usr/bin/vitre-session",
            "/usr/lib/artan/config/wayland/vitre-session",
            str(Path(__file__).resolve().parent.parent.parent / "config" / "wayland" / "vitre-session"),
        ]:
            if Path(cand).exists():
                session_cmd = cand
                break

        if session_cmd:
            logger.info(f"Starting session via {session_cmd}...")
            # Hide greeter window
            self.hide()
            QApplication.processEvents()

            try:
                # Launch session synchronously or via exec
                p = subprocess.Popen([session_cmd], env=os.environ.copy())
                p.wait()
            except Exception as e:
                logger.error(f"Session process error: {e}")

            # If session ends (user logged out), re-show login greeter!
            logger.info("Session terminated. Re-displaying login greeter...")
            self.lock_screen.show_lock()
            self.show()
            self.raise_()
        else:
            logger.warning("vitre-session binary not found, closing greeter.")
            self.close()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Vitre Greeter")
    app.setOrganizationName("Artan Linux")

    greeter = VitreGreeter()
    greeter.showFullScreen()
    sys.exit(app.exec())


# Compatibility Aliases
ArtanGreeter = VitreGreeter
GreeterWindow = VitreGreeter


if __name__ == "__main__":
    main()
