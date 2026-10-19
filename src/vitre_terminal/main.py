"""
Vitre Terminal - Application Entry Point (vitre-terminal)
Launches the native Qt6 / PySide6 terminal emulator for Artan Linux.
"""

import sys
import os
import argparse
from pathlib import Path

# Force UTF-8 encoding on standard I/O streams
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QFont

from src.vitre_terminal.window import TerminalWindow
from src.vitre_terminal.config import terminal_config
from src.vitre_shell.core.config import config as shell_config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def main():
    parser = argparse.ArgumentParser(description="Artan Linux Native Terminal Emulator")
    parser.add_argument(
        "-e", "--command", "--execute",
        dest="command",
        default="",
        help="Terminal içinde çalıştırılacak komut (örn: -e 'top' veya -e 'bash')"
    )
    parser.add_argument(
        "--working-directory",
        dest="working_dir",
        default="",
        help="Terminalin açılacağı başlangıç çalışma dizini"
    )
    # Alias for file manager / desktop widgets (backwards compat)
    parser.add_argument(
        "--dir",
        dest="working_dir",
        default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "-t", "--title",
        dest="title",
        default="Terminal",
        help="Pencere ve sekme başlangıç başlığı"
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version="Vitre Terminal 1.0.0.202610 (Karakurt)"
    )

    args, extra_args = parser.parse_known_args()

    # If remaining extra arguments passed without -e, join as command
    command = args.command
    if not command and extra_args:
        command = " ".join(extra_args)

    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
        app.setApplicationName("Vitre Terminal")
        # Stable xdg app_id for compositor-side window matching.
        app.setDesktopFileName("vitre-terminal.desktop")
        app.setOrganizationName("Artan Linux")

    # Apply Vitre Shell Theme base styles if available
    try:
        from src.vitre_shell.core.i18n import set_language
        set_language(shell_config.get("locale", "auto"))
        theme = Theme(shell_config)
        theme.apply(app)
        install_global_cursor_filter(app)
    except Exception:
        pass

    # Initialize Terminal Window
    window = TerminalWindow(
        initial_dir=args.working_dir,
        start_command=command
    )
    if args.title and args.title != "Terminal":
        window.tab_view.tab_bar.update_tab_title(window.tab_view.tab_bar.active_tab_id, args.title)

    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
