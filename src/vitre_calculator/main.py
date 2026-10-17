# -*- coding: utf-8 -*-
"""
Vitre Calculator (vitre-calculator) - Standalone Entry Point
Modern Frosted Acrylic Calculator for Artan Linux (Vitre DE).
Supports Normal (Standard) and Gelişmiş (Scientific/Advanced) calculation modes.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_calculator.app import VitreCalculatorApp


def main() -> int:
    """Initializes and executes the Vitre Calculator Application."""
    app = VitreCalculatorApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
