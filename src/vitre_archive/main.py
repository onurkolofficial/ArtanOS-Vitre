# -*- coding: utf-8 -*-
"""
Vitre Archive (vitre-archive) - Standalone Entry Point
Primary command-line and graphical launcher for Vitre Archive Manager.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_archive.app import VitreArchiveApp


def main() -> int:
    """Main application entry point."""
    app = VitreArchiveApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
