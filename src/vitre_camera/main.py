# -*- coding: utf-8 -*-
"""
Vitre Camera - Standalone CLI Entry Point
Modern System Camera Suite for Artan Linux (Vitre DE).
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_camera.app import VitreCameraApp


def main():
    """Application CLI entry point."""
    app = VitreCameraApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
