# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder (vitre-screcorder) - Main Executable Entry Point
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_screcorder.app import VitreScrecorderApp


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for vitre-screcorder."""
    app = VitreScrecorderApp()
    return app.run(argv)


if __name__ == "__main__":
    sys.exit(main())
