# -*- coding: utf-8 -*-
"""
Vitre Clock - Main Window & Embedded Scaffold (VitreClockWindow)
Powered by standard Vitre UI (VitreWindow) and modular MVVM architecture.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow
from src.vitre_clock.core.constants import (
    APP_ID, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_clock.controllers.clock_controller import ClockController
from src.vitre_clock.views.main_view import ClockMainView, ClockContentWidget


class VitreClockWindow(VitreWindow):
    """
    Standalone desktop window for Vitre Clock powered by standard Vitre UI.
    Hosts the ClockController and ClockMainView.
    """

    def __init__(self, initial_tab: str = "clock", parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Clock"),
            app_id=APP_ID,
            icon="clock",
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            maximizable=False,
            parent=parent
        )
        self.controller = ClockController(parent=self)
        self._init_ui()

        if initial_tab and initial_tab != "clock":
            self.content_widget.set_tab(initial_tab)

    def _init_ui(self):
        self.content_widget = ClockMainView(controller=self.controller, parent=self)
        self.set_content_widget(self.content_widget)


def create_clock_widget(theme=None) -> ClockContentWidget:
    """Factory function creating embedded Clock widget for Vitre Desktop Window Manager."""
    return ClockContentWidget(theme=theme)


__all__ = [
    "VitreClockWindow",
    "ClockMainView",
    "ClockContentWidget",
    "create_clock_widget",
]
