# -*- coding: utf-8 -*-
"""
Vitre Calculator - Main Window & Embedded Content Widget Scaffold
Powered by Vitre UI (VitreWindow) and modular MVVM architecture.
"""

from typing import Optional
from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow

from .core.constants import (
    CalcMode, AngleMode, NORMAL_WIDTH, ADVANCED_WIDTH, BASE_HEIGHT,
    MIN_WIDTH, MIN_HEIGHT, HISTORY_PANEL_WIDTH
)
from .controllers.calc_controller import CalculatorController
from .views.main_view import CalculatorMainView, CalculatorContentWidget


class VitreCalculatorWindow(VitreWindow):
    """
    Standalone desktop window for Vitre Calculator powered by standard Vitre UI.
    Hosts the CalculatorController and CalculatorMainView.
    """
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Calculator"),
            app_id="vitre-calculator",
            icon="calculator",
            width=NORMAL_WIDTH,
            height=BASE_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            maximizable=False,
            parent=parent
        )
        self.controller = CalculatorController(parent=self)
        self._restore_target_width: Optional[int] = None
        self._init_ui()

    def _init_ui(self):
        self.content_widget = CalculatorMainView(controller=self.controller, parent=self)
        self.set_content_widget(self.content_widget)

    def adjust_mode_size(self, is_advanced: bool, is_history_open: bool):
        """Dynamically adjusts window geometry when mode or history expands."""
        target_w = ADVANCED_WIDTH if is_advanced else NORMAL_WIDTH
        if is_history_open:
            target_w += HISTORY_PANEL_WIDTH

        min_w = (ADVANCED_WIDTH - 60) if is_advanced else MIN_WIDTH
        if is_history_open:
            min_w += HISTORY_PANEL_WIDTH
        self.setMinimumWidth(min_w)

        # If window is currently maximized, do NOT mutate active on-screen geometry!
        # Mutating geometry while maximized distorts Wayland/Qt state and leads to
        # movable maximized windows or layout collapsing.
        if self._frosted_is_maximized() or self.isMaximized():
            self._restore_target_width = target_w
            return

        current_geo = self.geometry()
        self.resize(target_w, current_geo.height())

    def changeEvent(self, event: QEvent):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            if not self.isMaximized() and not self._frosted_is_maximized():
                if self._restore_target_width:
                    target_w = self._restore_target_width
                    self._restore_target_width = None
                    self.resize(target_w, self.height())


def create_calculator_widget(theme=None) -> CalculatorContentWidget:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return CalculatorContentWidget(theme=theme)
