# -*- coding: utf-8 -*-
"""
Vitre Files (vitre-files) - Main Entry Point
Hardware-accelerated frosted acrylic file manager for ArtanOS (Vitre DE).
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_files.app import VitreFilesApp


def main() -> int:
    """Initializes and runs the Vitre Files Application."""
    try:
        from src.vitre_files.core.operations import start_operation_control_server
        start_operation_control_server()
    except Exception:
        pass
    app = VitreFilesApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
