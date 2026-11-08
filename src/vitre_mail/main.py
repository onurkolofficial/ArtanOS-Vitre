# -*- coding: utf-8 -*-
"""
Vitre Mail (vitre-mail) - Standalone Entry Point & Application
Modern native email client adhering to Vitre UI & Artan OS Application Architecture.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.application import VitreApplication
from src.vitre_mail.views.main_window import VitreMailWindow


class VitreMailApp(VitreApplication):
    """
    Vitre Mail Application.
    Manages single-instance lifecycle, theme propagation, and CLI arguments.
    """
    def __init__(self, parent=None):
        super().__init__(
            app_id="vitre-mail",
            app_title=_("Mail"),
            icon="mail",
            version="1.0.0",
            single_instance=True,
            parent=parent,
        )
        self.window: VitreMailWindow = None
        self._tray = None

    def on_init(self) -> None:
        """Invoked during early initialization."""
        pass

    def on_start(self) -> None:
        """Constructs primary window and launches user interface."""
        args = self.parsed_args
        start_in_tray = bool(getattr(args, "background", False) or getattr(args, "tray", False))

        self.window = VitreMailWindow()
        self.set_main_window(self.window)

        # Optional tray icon
        try:
            from src.vitre_mail.tray.mail_tray import VitreMailTrayIcon
            self._tray = VitreMailTrayIcon(self.window, self.window.storage)
            self._tray.show()
        except Exception as e:
            pass

        if getattr(args, "compose", False):
            self.window.show()
            self.window.content_widget.open_compose()
        elif not start_in_tray:
            self.window.show()

    def on_new_instance_invoked(self, argv: list, cwd: str) -> None:
        """Brings existing window to front when another instance is launched."""
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()
            if "--compose" in argv:
                self.window.content_widget.open_compose()


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Mail - Native Email Client"))
    parser.add_argument("--background", "--tray", action="store_true", help=_("Start minimized to system tray"))
    parser.add_argument("--compose", action="store_true", help=_("Open directly in compose mode"))
    parser.add_argument("--cli", action="store_true", help=_("Print configured accounts and unread message count"))

    # If --cli, run headless scan
    if "--cli" in sys.argv:
        from src.vitre_mail.core.storage import MailStorage
        storage = MailStorage()
        accounts = storage.get_accounts()
        print(f"{'ID':<12} {'Name':<24} {'Email':<30} {'Type'}")
        print("-" * 80)
        for acc in accounts:
            print(f"{acc.id:<12} {acc.name[:24]:<24} {acc.email[:30]:<30} {acc.type}")
        return 0

    return VitreMailApp.launch(argv=sys.argv)


if __name__ == "__main__":
    sys.exit(main())
