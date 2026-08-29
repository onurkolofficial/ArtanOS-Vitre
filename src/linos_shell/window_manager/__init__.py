"""
LinOS Shell Window Manager Package
Provides embedded, in-process window hosting and management for LinOS desktop applications.
"""

from src.linos_shell.window_manager.container import LinOSWindowContainer, LinOSTitleBar, WindowState
from src.linos_shell.window_manager.manager import LinOSWindowManager

__all__ = [
    "LinOSWindowContainer",
    "LinOSTitleBar",
    "WindowState",
    "LinOSWindowManager",
]
