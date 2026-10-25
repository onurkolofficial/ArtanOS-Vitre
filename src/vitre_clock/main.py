# -*- coding: utf-8 -*-
"""
Vitre Clock (vitre-clock) - Standalone Entry Point
Modern System Clock, Alarms, Stopwatch, and Countdown Timer for Artan Linux (Vitre DE).
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_clock.app import VitreClockApp


def main() -> int:
    """Initializes and executes the Vitre Clock Application."""
    app = VitreClockApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
