# -*- coding: utf-8 -*-
"""
Vitre UI - VitreSessionScreen & VitreGreeter (Oturum Açma / Greeter Ekranı)
Runs at system boot as the display manager / login greeter.
Authenticates user with PAM and launches the Artan Linux desktop session.
"""

import sys
import os
import subprocess
import logging
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QApplication, QMainWindow, QWidget
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QGuiApplication

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.lock_screen import VitreLockScreen

# Safe service bridge imports with fallback
try:
    from src.vitre_shell.core.i18n import _, subscribe
except Exception:
    def _(text: str) -> str:
        return text
    def subscribe(fn):
        pass

try:
    from src.vitre_shell.services.auth_service import auth_service
except Exception:
    class _DummyAuth:
        def get_system_users(self):
            return [{"username": "artan", "display_name": "Artan Linux User", "avatar": None}]
        def authenticate(self, username, password):
            return bool(password)
    auth_service = _DummyAuth()

logger = logging.getLogger("Vitre.SessionScreen")


class VitreSessionScreen(QMainWindow, VitreElementMixin):
    """
    Standalone Login Window & Session Screen for Artan Linux (Vitre Desktop).
    Embeds VitreLockScreen in 'session' mode and orchestrates the user desktop session lifecycle.
    """

    def __init__(
        self,
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = "sessionScreen",
        **kwargs
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme

        self.setWindowTitle(f"Artan Linux - {_('Login')}")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)

        # Embedded session lock screen
        self.lock_screen = VitreLockScreen(mode="session", theme=self.theme, parent=self)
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

    def show_screen(self):
        """Prepares and displays the session greeter window."""
        screen = QGuiApplication.primaryScreen() or QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())
        else:
            self.resize(1280, 800)
        self.showFullScreen()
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
            if u.get("username") == username:
                user_home = u.get("home", str(Path.home()))
                break
        os.environ["HOME"] = user_home

        # Resolve path to vitre-session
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
            self.hide()
            QApplication.processEvents()

            try:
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


# Compatibility Aliases
VitreGreeter = VitreSessionScreen
GreeterWindow = VitreSessionScreen
ArtanGreeter = VitreSessionScreen


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Vitre Greeter")
    app.setOrganizationName("Artan Linux")

    greeter = VitreSessionScreen()
    greeter.show_screen()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
