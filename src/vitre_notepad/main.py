# -*- coding: utf-8 -*-
"""
Vitre Notepad (vitre-notepad) - Standalone Entry Point
Modern, lightweight typography text editor and Markdown viewer.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_notepad.app import VitreNotepadApp


def main():
    """Main application entry point."""
    app = VitreNotepadApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
