# -*- coding: utf-8 -*-
"""
Vitre Demo App (vitre-demoapp)
Flagship showcase and architectural reference application for ArtanOS / Vitre Desktop.
Demonstrates the full application lifecycle and all Vitre UI widget capabilities.
"""

from .app import VitreDemoApp
from .window import VitreDemoWindow

__version__ = "1.0.0.202612"

__all__ = ["VitreDemoApp", "VitreDemoWindow", "__version__"]
