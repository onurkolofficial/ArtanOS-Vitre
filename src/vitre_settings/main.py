# -*- coding: utf-8 -*-
"""
Artan Linux Control Center & Settings Application (Vitre Ayarlar)
Standard entry point launching SettingsApp through VitreApplication framework.
"""

import sys
import os
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_settings.app import SettingsApp, print_cli_summary


def main() -> int:
    if "--cli" in sys.argv:
        print_cli_summary()
        return 0
    app = SettingsApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
