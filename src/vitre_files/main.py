"""
Vitre Files - Main Application Entrypoint
"""

import sys
import os
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.vitre_files.window import VitreFilesWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Vitre Files")
    # Stable xdg app_id: the compositor and the shell's window matching both
    # key off this, and applicationName alone yields an unstable value.
    app.setDesktopFileName("vitre-files.desktop")
    app.setOrganizationName("Artan Linux")

    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language, is_rtl
        set_language(config.get("locale", "auto"))
        if is_rtl():
            QApplication.setLayoutDirection(Qt.RightToLeft)
        else:
            QApplication.setLayoutDirection(Qt.LeftToRight)
        from src.vitre_shell.core.theme import Theme
        theme = Theme(config)
        theme.apply(app)
        from src.vitre_ui.dialogs.tooltip import install_vitre_tooltip_filter
        install_vitre_tooltip_filter(app)
        from src.vitre_shell.services.cursor_service import install_global_cursor_filter
        install_global_cursor_filter(app)
    except Exception:
        pass

    initial_path = None
    if len(sys.argv) > 1:
        cand = Path(sys.argv[1]).resolve()
        if cand.exists() and cand.is_dir():
            initial_path = cand

    win = VitreFilesWindow(initial_path=initial_path)
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
