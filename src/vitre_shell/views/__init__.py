# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Views, Overlays & Fullscreen Screens
"""
from src.vitre_shell.views.lock_screen import (
    VitreLockScreen,
    LockScreenOverlay,
    UserAvatar,
    VitreAvatar,
)
from src.vitre_shell.views.boot_splash import BootSplashScreen
from src.vitre_shell.views.greeter import (
    VitreSessionScreen,
    VitreGreeter,
    GreeterWindow,
)
from src.vitre_shell.views.window_switcher import AltTabSwitcherOverlay

__all__ = [
    "VitreLockScreen",
    "LockScreenOverlay",
    "UserAvatar",
    "VitreAvatar",
    "BootSplashScreen",
    "VitreSessionScreen",
    "VitreGreeter",
    "GreeterWindow",
    "AltTabSwitcherOverlay",
]
