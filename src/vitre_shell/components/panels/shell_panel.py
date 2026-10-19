# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Base Shell Panel (ShellPanel)
Specialized desktop panel surface inheriting directly from VitrePanel (src.vitre_ui).

Provides:
- Integration with Desktop window manager and event bus
- Shared service bridge and theme subscriptions
- Common launch dispatchers for GPU and Mail pills
- Volume scroll handler and system state propagation
"""

from typing import Optional
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_ui import VitrePanel
from src.vitre_shell.core.i18n import _


class ShellPanel(VitrePanel):
    """
    Common base panel for Artan Linux desktop panels.
    Inherits all frosted glass rendering, section layouts, and dock capabilities from VitrePanel.
    """

    def __init__(self, bridge, theme, variant="single_bottom", parent: Optional[QWidget] = None):
        super().__init__(bridge=bridge, theme=theme, variant=variant, parent=parent)

    def _find_desktop(self):
        """Locates the primary VitreDesktop window instance."""
        try:
            w = self.window()
            if w is not None and hasattr(w, "_hide_flyouts"):
                return w
            for top in QApplication.topLevelWidgets():
                if hasattr(top, "_hide_flyouts") and hasattr(top, "tray_flyout"):
                    return top
        except Exception:
            pass
        return None

    def _launch_gpu_settings_from_pill(self):
        """Launches GPU graphics settings after cleanly hiding any active flyouts."""
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-drivers --gpu-settings") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            if hasattr(self.bridge, "launch_app"):
                self.bridge.launch_app("vitre-drivers --gpu-settings")
        except Exception:
            pass

    def _launch_drivers_from_pill(self):
        """Launches Driver Manager after cleanly hiding any active flyouts."""
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-drivers") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            if hasattr(self.bridge, "launch_app"):
                self.bridge.launch_app("vitre-drivers")
        except Exception:
            pass

    def _launch_mail_from_pill(self):
        """Launches Vitre Mail after cleanly hiding any active flyouts."""
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-mail") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            if hasattr(self.bridge, "launch_app"):
                self.bridge.launch_app("vitre-mail")
        except Exception:
            pass

    def update_theme(self):
        """Theme refresh compatibility method for desktop shell."""
        super().update_theme()

    def _power_menu(self):
        """Opens desktop session power menu relative to power button."""
        desk = self._find_desktop()
        if desk and hasattr(desk, "show_session_menu") and hasattr(self, "power_btn"):
            desk.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))


class Panel(ShellPanel):
    """
    Backward-compatible Desktop Shell Panel.
    Inherits directly from ShellPanel (which inherits from VitrePanel in src.vitre_ui).
    Supports variant='top' and variant='single_bottom'.
    """
    pass


__all__ = ["ShellPanel", "Panel", "VitrePanel"]
