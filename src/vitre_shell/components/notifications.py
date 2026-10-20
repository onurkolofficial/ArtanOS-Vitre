# -*- coding: utf-8 -*-
"""
Notifications Stack and Notification Card for Vitre Desktop Environment.
Integrated with Vitre UI Dialogs & Surfaces Subsystem.
"""
from typing import Optional, Dict, Any

from PySide6.QtWidgets import QWidget
from src.vitre_ui.dialogs.notification import (
    VitreNotificationCard,
    VitreNotificationStack,
)


class NotificationCard(VitreNotificationCard):
    """
    Desktop toast notification card.
    Subclasses VitreNotificationCard (Vitre UI) for hardware-accelerated frosted glass,
    progress indicators, and modern typography.
    """
    def __init__(self, notif: dict, theme=None, parent: Optional[QWidget] = None, **kwargs):
        super().__init__(notif=notif, theme=theme, parent=parent, **kwargs)


class NotificationStack(VitreNotificationStack):
    """
    Floating responsive container for toast notifications positioned on the desktop.
    Subclasses VitreNotificationStack (Vitre UI).
    """
    def __init__(self, bridge=None, theme=None, parent: Optional[QWidget] = None, **kwargs):
        super().__init__(bridge=bridge, theme=theme, parent=parent, **kwargs)


__all__ = [
    "NotificationCard",
    "NotificationStack",
    "VitreNotificationCard",
    "VitreNotificationStack",
]
