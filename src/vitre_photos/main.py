# -*- coding: utf-8 -*-
"""
Vitre Photos (vitre-photos) - Standalone Entry Point
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_photos.app import VitrePhotosApp


def main() -> int:
    """Initializes and executes the Vitre Photos Application."""
    app = VitrePhotosApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
