# -*- coding: utf-8 -*-
"""
Vitre Shell - Lock Screen (Kilit Ekranı)
Re-exports the standardized Vitre UI lock screen components from `src.vitre_ui.surfaces.lock_screen`.
Leverages centralized VitreBackdrop frosted glass blur, noise grain, and highlight scrim levels.
"""

from src.vitre_ui.surfaces.lock_screen import (
    VitreLockScreen,
    LockScreenOverlay,
    VitreLoginCard,
    LoginCard,
    VitreAuthCard,
    VitreUserListDrawer,
    UserListDrawer,
)
from src.vitre_ui.controls.avatar import VitreAvatar, UserAvatar
from src.vitre_ui.controls.logo import VitreLogo, VitreSystemLogo, ArtanSystemLogo

__all__ = [
    "VitreLockScreen",
    "LockScreenOverlay",
    "VitreLoginCard",
    "LoginCard",
    "VitreAuthCard",
    "VitreUserListDrawer",
    "UserListDrawer",
    "VitreAvatar",
    "UserAvatar",
    "VitreLogo",
    "VitreSystemLogo",
    "ArtanSystemLogo",
]
