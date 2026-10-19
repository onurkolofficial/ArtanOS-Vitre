# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Views, Overlays & Fullscreen Screens
"""
from src.vitre_shell.views.lock_screen import LockScreenOverlay, UserAvatar
from src.vitre_shell.views.boot_splash import BootSplashScreen
from src.vitre_shell.views.greeter import GreeterWindow
from src.vitre_shell.views.window_switcher import AltTabSwitcherOverlay

__all__ = [
    "LockScreenOverlay",
    "UserAvatar",
    "BootSplashScreen",
    "GreeterWindow",
    "AltTabSwitcherOverlay",
]
