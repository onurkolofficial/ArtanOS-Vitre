# -*- coding: utf-8 -*-
"""
Vitre Mail (vitre-mail) - Standalone Entry Point & Application
Modern native email client adhering to Vitre UI & ArtanOS Application Architecture.
"""

import sys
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
            version="1.0.0.202612",
            single_instance=True,
            parent=parent,
        )
        self.window: VitreMailWindow = None
        self._tray = None

    def on_init(self) -> None:
        """Invoked during early initialization."""
        pass

    def _create_arg_parser(self):
        """Adds mail-specific CLI options to the standard Vitre parser."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--background", "--tray",
            dest="background",
            action="store_true",
            help=_("Start minimized to system tray"),
        )
        parser.add_argument(
            "--compose",
            action="store_true",
            help=_("Open directly in compose mode"),
        )
        parser.add_argument(
            "--open-mail",
            dest="open_mail",
            default=None,
            help=_("Open a specific message by id"),
        )
        parser.add_argument(
            "--cli",
            action="store_true",
            help=_("Print configured accounts and unread message count"),
        )
        return parser

    def on_start(self) -> None:
        """Constructs primary window and launches user interface."""
        args = self.parsed_args
        start_in_tray = bool(getattr(args, "background", False))

        self.window = VitreMailWindow()
        self.set_main_window(self.window)

        # Optional tray icon
        try:
            from src.vitre_mail.tray.mail_tray import VitreMailTrayIcon
            self._tray = VitreMailTrayIcon(self.window, self.window.storage)
            self._tray.show()
        except Exception as e:
            pass

        deep_link = getattr(args, "open_mail", None)
        if getattr(args, "compose", False):
            self.window.show()
            self.window.content_widget.open_compose()
        elif deep_link:
            self.window.show()
            self._open_mail(str(deep_link))
        elif start_in_tray:
            self.window.hide()
        else:
            self.window.show()

    def _open_mail(self, mail_id: str) -> bool:
        """Brings the window up and selects the requested message."""
        if not self.window:
            return False
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        try:
            return bool(self.window.content_widget.open_message(mail_id))
        except Exception:
            return False

    def on_new_instance(self, args: list, cwd: str) -> None:
        """Handles deep-links forwarded from a second launch."""
        super().on_new_instance(args, cwd)
        if not self.window:
            return

        for i, arg in enumerate(args):
            if arg == "--compose":
                self.window.content_widget.open_compose()
                return
            if arg == "--open-mail" and i + 1 < len(args):
                self._open_mail(args[i + 1])
                return
            if arg.startswith("--open-mail="):
                self._open_mail(arg.split("=", 1)[1])
                return

    # Kept for callers that use the legacy hook name.
    def on_new_instance_invoked(self, argv: list, cwd: str) -> None:
        self.on_new_instance(argv, cwd)


def main():
    # Headless status scan used by diagnostics/scripts.
    if "--cli" in sys.argv:
        from src.vitre_mail.core.storage import MailStorage
        storage = MailStorage()
        accounts = storage.get_accounts()
        counts = storage.get_unread_counts()
        print(f"{'ID':<12} {'Name':<24} {'Email':<30} {'Type'}")
        print("-" * 80)
        for acc in accounts:
            print(f"{acc.id:<12} {acc.name[:24]:<24} {acc.email[:30]:<30} {acc.type}")
        print("-" * 80)
        print(f"Unread: {counts.get('total', 0)}  Accounts: {len(accounts)}")
        return 0

    return VitreMailApp.launch(argv=sys.argv)


if __name__ == "__main__":
    sys.exit(main())
