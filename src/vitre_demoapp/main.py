# -*- coding: utf-8 -*-
"""
Vitre Demo App (vitre-demoapp) - Standalone Entry Point
Modern acrylic showcase and reference application for Artan OS / Vitre Desktop.
Demonstrates the full VitreApplication lifecycle, services, and UI component catalog.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_demoapp.app import VitreDemoApp


def main() -> int:
    """Initializes and executes the Vitre Demo Showcase Application."""
    app = VitreDemoApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
