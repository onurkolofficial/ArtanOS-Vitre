# -*- coding: utf-8 -*-
"""
Vitre Calculator - Unified Main View (CalculatorMainView)
Assembled primary calculator interface containing:
- Header toolbar with segmented Mode switcher (Standard / Scientific) and History toggle
- Frosted acrylic calculation display
- Responsive Standard & Scientific keypads
- Collapsible calculation history side drawer
- Governed by CalculatorController
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QApplication
from PySide6.QtGui import QKeyEvent

from src.vitre_shell.i18n import _
from src.vitre_ui import (
    QVitreButton, QVitreSegmentedControl, SvgIconHelper
)

from ..core.constants import (
    CalcMode, AngleMode, NORMAL_WIDTH, ADVANCED_WIDTH, BASE_HEIGHT, HISTORY_PANEL_WIDTH
)
from ..controllers.calc_controller import CalculatorController
from ..widgets.display import CalculatorDisplayWidget
from ..widgets.keypad import CalculatorKeypad
from ..widgets.history_panel import CalculatorHistoryPanel


class CalculatorMainView(QWidget):
    """
    Main assembled calculator view widget.
    Can run standalone inside VitreCalculatorWindow or embedded directly
    within the Vitre Desktop Window Manager.
    """
    mode_switched = Signal(str)  # ("normal" or "advanced")

    NORMAL_WIDTH = NORMAL_WIDTH
    ADVANCED_WIDTH = ADVANCED_WIDTH
    BASE_HEIGHT = BASE_HEIGHT

    # Window management hint: Calculator is designed with fixed aspect ratios
    maximizable = False

    def __init__(self, controller: Optional[CalculatorController] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("calculatorContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._is_dark: bool = True
        self._detect_theme()

        self.controller = controller or CalculatorController(parent=self)
        self.engine = self.controller.engine

        self._init_ui()
        self._connect_signals()
        self.set_theme(self._is_dark)

    def is_maximizable(self) -> bool:
        """Window management hook declaring this view does not support maximization."""
        return False

    def _detect_theme(self):
        try:
            from src.vitre_shell.core.config import config
            mode = config.get("theme.mode", "dark")
            self._is_dark = (mode == "dark")
        except Exception:
            self._is_dark = True

    def _init_ui(self):
        self.root_layout = QHBoxLayout(self)
        self.root_layout.setContentsMargins(10, 8, 10, 10)
        self.root_layout.setSpacing(8)

        # ---------------------------------------------------------------------
        # Left/Main Calculation Column
        # ---------------------------------------------------------------------
        self.main_col = QWidget(self)
        self.main_col.setObjectName("calculatorMainCol")
        self.main_col_layout = QVBoxLayout(self.main_col)
        self.main_col_layout.setContentsMargins(0, 0, 0, 0)
        self.main_col_layout.setSpacing(8)

        # 1. Top Header Bar (Segmented Mode Switcher & History Toggle)
        self.header_bar = QWidget(self.main_col)
        self.header_bar.setObjectName("calculatorHeaderBar")
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(4, 2, 4, 2)
        header_layout.setSpacing(8)

        # Segmented Mode Switcher (QVitreSegmentedControl)
        self.mode_switcher = QVitreSegmentedControl(
            parent=self.header_bar,
            segments=[
                (CalcMode.NORMAL, _("Standard")),
                (CalcMode.ADVANCED, _("Scientific")),
            ],
            default_key=CalcMode.NORMAL,
            radius=8.0,
            font_size=10,
            item_padding=16,
            min_item_width=86
        )
        self.mode_switcher.current_changed.connect(self.set_mode)
        header_layout.addWidget(self.mode_switcher)
        header_layout.addStretch(1)

        # History Drawer Toggle Button (QVitreButton)
        self.btn_history = QVitreButton(self.header_bar, variant="ghost", size="icon")
        self.btn_history.setObjectName("btnHistoryToggle")
        self.btn_history.setFixedSize(32, 30)
        self.btn_history.setCheckable(True)
        self.btn_history.setChecked(False)
        self.btn_history.set_icon_name("history", 16)
        self.btn_history.setToolTip(_("Calculation History (Ctrl+H)"))
        self.btn_history.setFocusPolicy(Qt.NoFocus)
        self.btn_history.clicked.connect(self.toggle_history)
        header_layout.addWidget(self.btn_history)

        self.main_col_layout.addWidget(self.header_bar)

        # 2. Acrylic Display Widget
        self.display = CalculatorDisplayWidget(is_dark=self._is_dark, parent=self.main_col)
        self.main_col_layout.addWidget(self.display)

        # 3. Keypad Widget (Normal & Scientific)
        self.keypad = CalculatorKeypad(self.engine, is_dark=self._is_dark, parent=self.main_col)
        self.main_col_layout.addWidget(self.keypad, 1)

        self.root_layout.addWidget(self.main_col, 1)

        # ---------------------------------------------------------------------
        # Right Collapsible History Drawer
        # ---------------------------------------------------------------------
        self.history_panel = CalculatorHistoryPanel(is_dark=self._is_dark, parent=self)
        self.history_panel.setVisible(False)
        self.history_panel.close_requested.connect(self.toggle_history)
        self.history_panel.clear_requested.connect(self.controller.clear_history)
        self.history_panel.item_recalled.connect(lambda item: self.engine.recall_history_item(item))
        self.root_layout.addWidget(self.history_panel)

        self.set_mode(CalcMode.NORMAL)

    def _connect_signals(self):
        # Engine -> Display
        self.engine.display_changed.connect(self.display.update_display)
        self.engine.memory_changed.connect(self.display.set_memory_state)
        self.engine.history_changed.connect(self.history_panel.update_history)
        self.engine.angle_mode_changed.connect(self.display.set_angle_mode)

        # Display -> Engine
        self.display.angle_mode_clicked.connect(self.engine.toggle_angle_mode)

        # Controller -> View
        self.controller.history_toggled.connect(self._on_history_toggled)

        # Initial UI synchronization with existing engine state
        self.display.update_display(self.engine.display_text, self.engine.expression_text)
        self.display.set_memory_state(self.engine.has_memory, self.engine.memory_value)
        self.display.set_angle_mode(self.engine.angle_mode)
        self.history_panel.update_history(self.engine.get_history())

    # -------------------------------------------------------------------------
    # Mode & History Toggling
    # -------------------------------------------------------------------------
    def set_mode(self, mode: str):
        self.controller.set_mode(mode)
        is_adv = (mode == CalcMode.ADVANCED)
        if hasattr(self, "mode_switcher") and self.mode_switcher.current() != mode:
            self.mode_switcher.blockSignals(True)
            self.mode_switcher.set_current(mode)
            self.mode_switcher.blockSignals(False)

        self.display.set_mode(mode)
        self.keypad.set_mode(mode)
        self.mode_switched.emit(mode)

        # Notify host window for dynamic resize if available
        win = self.window()
        if win and hasattr(win, "adjust_mode_size"):
            win.adjust_mode_size(is_adv, self.controller.is_history_open())

    def toggle_history(self):
        is_open = self.controller.toggle_history()

    @property
    def _history_open(self) -> bool:
        return self.controller.is_history_open()

    @_history_open.setter
    def _history_open(self, val: bool):
        self.controller._history_open = bool(val)
        self.history_panel.setVisible(self.controller._history_open)
        self.btn_history.setChecked(self.controller._history_open)

    def _on_history_toggled(self, is_open: bool):
        self.history_panel.setVisible(is_open)
        self.btn_history.setChecked(is_open)

        win = self.window()
        if win and hasattr(win, "adjust_mode_size"):
            win.adjust_mode_size(self.engine.calc_mode == CalcMode.ADVANCED, is_open)

    # -------------------------------------------------------------------------
    # Keyboard Event Handler
    # -------------------------------------------------------------------------
    def keyPressEvent(self, event: QKeyEvent):
        handled = self.controller.handle_key_event(event)
        if handled:
            event.accept()
        else:
            super().keyPressEvent(event)

    # -------------------------------------------------------------------------
    # Theme Styling
    # -------------------------------------------------------------------------
    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.btn_history.set_icon_name("history", 16)

        self.display.set_theme(is_dark)
        self.keypad.set_theme(is_dark)
        self.history_panel.set_theme(is_dark)

        self.setStyleSheet("""
            QWidget#calculatorContentWidget, QWidget#calculatorMainCol,
            QWidget#calculatorHeaderBar {
                background: transparent;
            }
        """)


# Backward-compatibility alias
CalculatorContentWidget = CalculatorMainView
