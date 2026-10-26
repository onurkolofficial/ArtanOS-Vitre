# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - Standalone Login Greeter Application (Oturum Ekranı)
Runs at system boot as the display manager / login greeter.
Re-exports the standardized Vitre UI session screen components from `src.vitre_ui.surfaces.session_screen`.
"""

import sys
from PySide6.QtWidgets import QApplication

from src.vitre_ui.surfaces.session_screen import (
    VitreSessionScreen,
    VitreGreeter,
    GreeterWindow,
    ArtanGreeter,
    main as session_screen_main,
)

__all__ = [
    "VitreSessionScreen",
    "VitreGreeter",
    "GreeterWindow",
    "ArtanGreeter",
    "main",
]


def main():
    session_screen_main()


if __name__ == "__main__":
    main()
