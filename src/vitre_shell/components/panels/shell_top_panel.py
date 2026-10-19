# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Top Desktop Panel (ShellTopPanel)
Dedicated top bar component for the Vitre Desktop Environment.
Provides the Application Brand Menu, Workspace Bar, Centered Clock, GPU & Mail status pills,
System Tray chevron, Quick Settings pill, and Notification Bell.
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.components.panels.shell_panel import ShellPanel


class ShellTopPanel(ShellPanel):
    """
    Floating top bar for Vitre Desktop (Dual Mode).
    Specialized ShellPanel implementation configured with variant='top'.
    """

    def __init__(self, bridge, theme, parent: Optional[QWidget] = None):
        super().__init__(bridge=bridge, theme=theme, variant="top", parent=parent)
        self.setObjectName("topPanel")
        self.height_hint = getattr(theme, "panel_height", 44) if theme else 44
        self.setFixedHeight(self.height_hint)


__all__ = ["ShellTopPanel"]
