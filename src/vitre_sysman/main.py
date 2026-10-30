# -*- coding: utf-8 -*-
"""
Vitre System Manager (vitre-sysman) - Standalone Entry Point
Artan OS Hardware Performance Monitor & Task Manager.
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_sysman.app import VitreSysmanApp


def main() -> int:
    """Initializes and runs the native Vitre System Manager application."""
    app = VitreSysmanApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
