"""
Vitre Shell Window Manager Package
Provides embedded, in-process window hosting and management for Artan Linux desktop applications.
"""

from src.vitre_shell.window_manager.container import VitreWindowContainer, VitreTitleBar, WindowState
from src.vitre_shell.window_manager.manager import VitreWindowManager

__all__ = [
    "VitreWindowContainer",
    "VitreTitleBar",
    "WindowState",
    "VitreWindowManager",
]
