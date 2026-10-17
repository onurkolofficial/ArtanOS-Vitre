# -*- coding: utf-8 -*-
"""
Vitre Calculator - Scientific Calculator View (ScientificCalculatorView)
Screen dedicated to extended trigonometry, powers, roots, and advanced functions.
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout

from ..core.constants import CalcMode
from ..core.calc_engine import CalcEngine
from ..controllers.calc_controller import CalculatorController
from ..widgets.display import CalculatorDisplayWidget
from ..widgets.keypad import CalculatorKeypad


class ScientificCalculatorView(QWidget):
    """
    Scientific calculator screen providing dual-pane keypad and advanced mathematical operations.
    """
    def __init__(self, controller: Optional[CalculatorController] = None, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.controller = controller or CalculatorController(parent=self)
        self.engine = self.controller.engine
        self._is_dark = is_dark

        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # 1. Display
        self.display = CalculatorDisplayWidget(is_dark=self._is_dark, parent=self)
        self.display.set_mode(CalcMode.ADVANCED)
        layout.addWidget(self.display)

        # 2. Keypad in Scientific Mode
        self.keypad = CalculatorKeypad(self.engine, is_dark=self._is_dark, parent=self)
        self.keypad.set_mode(CalcMode.ADVANCED)
        layout.addWidget(self.keypad, 1)

    def _connect_signals(self):
        self.engine.display_changed.connect(self.display.update_display)
        self.engine.memory_changed.connect(self.display.set_memory_state)
        self.engine.angle_mode_changed.connect(self.display.set_angle_mode)
        self.display.angle_mode_clicked.connect(self.engine.toggle_angle_mode)

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.display.set_theme(is_dark)
        self.keypad.set_theme(is_dark)
