"""
Vitre Store - Main Application Entrypoint
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

from src.vitre_store.window import VitreStoreWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Vitre Store")
    app.setOrganizationName("Artan Linux")

    import os
    from src.vitre_ui.core.application import SingleInstanceGuard
    guard = SingleInstanceGuard("vitre-store", app)
    if not guard.check_and_bind(sys.argv, os.getcwd()):
        return 0

    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language
        set_language(config.get("locale", "auto"))
        from src.vitre_shell.core.theme import Theme
        theme = Theme(config)
        theme.apply(app)
        from src.vitre_shell.services.cursor_service import install_global_cursor_filter
        install_global_cursor_filter(app)
    except Exception:
        pass

    start_app_id = sys.argv[1] if len(sys.argv) > 1 else None

    win = VitreStoreWindow(start_app_id=start_app_id)
    win.show()

    def _handle_incoming_store(forwarded_args, cwd):
        if win.isMinimized():
            win.showNormal()
        win.show()
        win.raise_()
        win.activateWindow()
        if forwarded_args and len(forwarded_args) > 0:
            target_aid = forwarded_args[0]
            if hasattr(win, "open_app_detail"):
                win.open_app_detail(target_aid)

    guard.message_received.connect(_handle_incoming_store)
    app.aboutToQuit.connect(guard.close)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
