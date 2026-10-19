# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Dedicated Panel Subsystem
Provides specialized desktop panels and control widgets conforming to the Artan Vitre UI architecture.
"""
from src.vitre_shell.components.panels.shell_panel import ShellPanel, Panel, VitrePanel
from src.vitre_shell.components.panels.shell_top_panel import ShellTopPanel
from src.vitre_shell.components.panels.shell_bottom_panel import ShellBottomPanel
from src.vitre_shell.components.panels.widgets import (
    BrandButton,
    WorkspaceBar,
    ClockWidget,
    StatusPill,
    TrayToggleButton,
    NotifBadgeButton,
    GpuPill,
    MailPill,
)

__all__ = [
    "ShellPanel",
    "ShellTopPanel",
    "ShellBottomPanel",
    "Panel",
    "VitrePanel",
    "BrandButton",
    "WorkspaceBar",
    "ClockWidget",
    "StatusPill",
    "TrayToggleButton",
    "NotifBadgeButton",
    "GpuPill",
    "MailPill",
]
