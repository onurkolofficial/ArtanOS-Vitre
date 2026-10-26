# -*- coding: utf-8 -*-
"""
Vitre Package Installer (vitre-debinstaller) - Standalone Entry Point
Graphical .deb package installer for Artan Linux (Vitre Desktop Environment).
Powered by VitreApplication, VitreWindow, and modular MVC architecture.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_debinstaller.app import VitreDebInstallerApp


def main():
    app = VitreDebInstallerApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
