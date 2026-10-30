# -*- coding: utf-8 -*-
"""
Vitre System Manager - Main Application Window (VitreSysmanWindow)
Built on standard VitreWindow, VitreHeaderBar, and modular Vitre UI architecture.
"""

from typing import Optional

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow
from src.vitre_sysman.core.constants import APP_ID
from src.vitre_sysman.views.main_view import (
    SysmanMainView, SysmanContentWidget, create_sysman_widget
)


class VitreSysmanWindow(VitreWindow):
    """
    Standard native standalone application window for Vitre System Manager.
    Inherits acrylic backdrop, blur shaders, VitreHeaderBar, and responsive scaling.
    """

    def __init__(self, parent: Optional[QWidget] = None, start_collector: bool = True):
        super().__init__(
            title=_("System Manager"),
            app_id=APP_ID,
            icon="sysman",
            width=1020,
            height=640,
            min_width=880,
            min_height=560,
            parent=parent,
        )

        self.content_widget = SysmanContentWidget(parent=self, start_collector=start_collector)
        self.set_content_widget(self.content_widget)
        self.content_widget.attach_to_titlebar(self.header_bar)

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            try:
                self.content_widget.cleanup()
            except Exception:
                pass
        super().closeEvent(event)


__all__ = [
    "VitreSysmanWindow",
    "SysmanMainView",
    "SysmanContentWidget",
    "create_sysman_widget",
]
