# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Bottom Panel & DockBar (ShellBottomPanel)
Dedicated bottom bar component for the Vitre Desktop Environment.
Provides the Application Brand Menu, Centered App Dock with Drag/Drop Reordering,
GPU & Mail status pills, System Tray chevron, Quick Settings pill, Notification Bell,
and Right-anchored Clock & Calendar.
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.components.panels.shell_panel import ShellPanel


class ShellBottomPanel(ShellPanel):
    """
    Floating single bottom panel and dock for Vitre Desktop (Single Bottom Mode).
    Specialized ShellPanel implementation configured with variant='single_bottom'.
    """

    def __init__(self, bridge, theme, parent: Optional[QWidget] = None):
        super().__init__(bridge=bridge, theme=theme, variant="single_bottom", parent=parent)
        self.setObjectName("singleBottomPanel")
        self.height_hint = getattr(theme, "dock_height", 52) if theme else 52
        self.setFixedHeight(self.height_hint)


__all__ = ["ShellBottomPanel"]
