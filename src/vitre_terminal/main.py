# -*- coding: utf-8 -*-
"""
Vitre Terminal - Application Entry Point (vitre-terminal)
Launches the native Qt6 / PySide6 terminal emulator for Artan Linux.
"""

import sys
from pathlib import Path

# Force UTF-8 encoding on standard I/O streams
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_terminal.app import VitreTerminalApp


def main() -> int:
    """Initializes and executes the Vitre Terminal Application."""
    app = VitreTerminalApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
