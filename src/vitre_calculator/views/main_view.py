# -*- coding: utf-8 -*-
"""
Vitre Calculator - Unified Main View (CalculatorMainView)
Assembled primary calculator interface containing:
- Header toolbar with segmented Mode switcher (Standard / Scientific), History toggle, and Settings trigger
- Frosted acrylic calculation display
- Responsive Standard & Scientific keypads
- Collapsible calculation history side drawer
- Inline non-modal Settings & About View (swapped in view_stack)
- Governed by CalculatorController
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QApplication, QStackedWidget
from PySide6.QtGui import QKeyEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreButton, VitreSegmentedControl, SvgIconHelper, VitreTheme, VitrePalette
)

from ..core.constants import (
    CalcMode, AngleMode, NORMAL_WIDTH, ADVANCED_WIDTH, BASE_HEIGHT, HISTORY_PANEL_WIDTH
)
from ..controllers.calc_controller import CalculatorController
from ..layouts.display import CalculatorDisplayWidget
from ..layouts.keypad import CalculatorKeypad
from ..layouts.history_panel import CalculatorHistoryPanel
from .settings_view import CalculatorSettingsView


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
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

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
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        self.view_stack = QStackedWidget(self)
        self.view_stack.setObjectName("calcViewStack")
        self.view_stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.view_stack.setStyleSheet("background: transparent;")

        # ---------------------------------------------------------------------
        # Page 0: Main Calculation Page (Keypad + Display + History)
        # ---------------------------------------------------------------------
        self.calc_page = QWidget(self.view_stack)
        self.calc_page.setObjectName("calcMainPage")
        self.calc_layout = QHBoxLayout(self.calc_page)
        self.calc_layout.setContentsMargins(10, 8, 10, 10)
        self.calc_layout.setSpacing(8)

        # Left/Main Calculation Column
        self.main_col = QWidget(self.calc_page)
        self.main_col.setObjectName("calculatorMainCol")
        self.main_col_layout = QVBoxLayout(self.main_col)
        self.main_col_layout.setContentsMargins(0, 0, 0, 0)
        self.main_col_layout.setSpacing(8)

        # 1. Top Header Bar (Segmented Mode Switcher, History Toggle, Settings)
        self.header_bar = QWidget(self.main_col)
        self.header_bar.setObjectName("calculatorHeaderBar")
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(4, 2, 4, 2)
        header_layout.setSpacing(6)

        # Segmented Mode Switcher (VitreSegmentedControl)
        self.mode_switcher = VitreSegmentedControl(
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

        # History Drawer Toggle Button (VitreButton)
        self.btn_history = VitreButton(self.header_bar, variant="ghost", size="icon")
        self.btn_history.setObjectName("btnHistoryToggle")
        self.btn_history.setFixedSize(32, 30)
        self.btn_history.setCheckable(True)
        self.btn_history.setChecked(False)
        self.btn_history.set_icon_name("history", 16)
        self.btn_history.setToolTip(_("Calculation History (Ctrl+H)"))
        self.btn_history.setFocusPolicy(Qt.NoFocus)
        self.btn_history.clicked.connect(self.toggle_history)
        header_layout.addWidget(self.btn_history)

        # Settings Trigger Button (VitreButton)
        self.btn_settings = VitreButton(self.header_bar, variant="ghost", size="icon")
        self.btn_settings.setObjectName("btnSettingsToggle")
        self.btn_settings.setFixedSize(32, 30)
        self.btn_settings.set_icon_name("settings", 16)
        self.btn_settings.setToolTip(_("Ayarlar (Ctrl+,)"))
        self.btn_settings.setFocusPolicy(Qt.NoFocus)
        self.btn_settings.clicked.connect(self.show_settings)
        header_layout.addWidget(self.btn_settings)

        self.main_col_layout.addWidget(self.header_bar)

        # 2. Acrylic Display Widget
        self.display = CalculatorDisplayWidget(is_dark=self._is_dark, parent=self.main_col)
        self.main_col_layout.addWidget(self.display)

        # 3. Keypad Widget (Normal & Scientific)
        self.keypad = CalculatorKeypad(self.engine, is_dark=self._is_dark, parent=self.main_col)
        self.main_col_layout.addWidget(self.keypad, 1)

        self.calc_layout.addWidget(self.main_col, 1)

        # Right Collapsible History Drawer
        self.history_panel = CalculatorHistoryPanel(is_dark=self._is_dark, parent=self.calc_page)
        self.history_panel.setVisible(False)
        self.history_panel.close_requested.connect(self.toggle_history)
        self.history_panel.clear_requested.connect(self.controller.clear_history)
        self.history_panel.item_recalled.connect(lambda item: self.engine.recall_history_item(item))
        self.calc_layout.addWidget(self.history_panel)

        self.view_stack.addWidget(self.calc_page)

        # ---------------------------------------------------------------------
        # Page 1: Inline Settings View
        # ---------------------------------------------------------------------
        self.settings_view = CalculatorSettingsView(parent=self.view_stack)
        self.settings_view.back_requested.connect(self.show_calculator)
        self.settings_view.theme_override_changed.connect(self._on_theme_override_changed)
        self.settings_view.mode_changed.connect(self._on_settings_mode_changed)
        self.settings_view.angle_mode_changed.connect(self._on_settings_angle_mode_changed)
        self.view_stack.addWidget(self.settings_view)

        self.root_layout.addWidget(self.view_stack, 1)

        init_mode = self.settings_view._settings.get("mode", CalcMode.NORMAL)
        init_angle = self.settings_view._settings.get("angle_mode", AngleMode.DEG)
        self.engine.angle_mode = init_angle
        self.set_mode(init_mode)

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
    # Inline View Swapping
    # -------------------------------------------------------------------------
    def show_settings(self):
        """Swaps inline view to Settings."""
        self.view_stack.setCurrentWidget(self.settings_view)

    def show_calculator(self):
        """Swaps inline view back to Calculator."""
        self.view_stack.setCurrentWidget(self.calc_page)

    def _on_settings_mode_changed(self, mode: str):
        self.set_mode(mode)
        if hasattr(self, "mode_switcher") and self.mode_switcher.current() != mode:
            self.mode_switcher.set_current(mode)

    def _on_settings_angle_mode_changed(self, angle_mode: str):
        if hasattr(self, "engine"):
            self.engine.angle_mode = angle_mode

    def toggle_settings(self):
        """Toggles between Calculator and Settings views."""
        if self.is_settings_open():
            self.show_calculator()
        else:
            self.show_settings()

    def is_settings_open(self) -> bool:
        """Returns True if the settings view is currently displayed."""
        return self.view_stack.currentWidget() == self.settings_view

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

        win = self.window()
        if win and hasattr(win, "adjust_mode_size"):
            win.adjust_mode_size(is_adv, self.controller.is_history_open())

        self.mode_switched.emit(mode)

    def toggle_history(self):
        self.controller.toggle_history()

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
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_Comma:
            self.toggle_settings()
            event.accept()
            return

        if event.key() == Qt.Key_Escape and self.is_settings_open():
            self.show_calculator()
            event.accept()
            return

        handled = self.controller.handle_key_event(event)
        if handled:
            event.accept()
        else:
            super().keyPressEvent(event)

    # -------------------------------------------------------------------------
    # Theme Styling & Palette Override
    # -------------------------------------------------------------------------
    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.btn_history.set_icon_name("history", 16)
        if hasattr(self, "btn_settings"):
            self.btn_settings.set_icon_name("settings", 16)

        self.display.set_theme(is_dark)
        self.keypad.set_theme(is_dark)
        self.history_panel.set_theme(is_dark)

        self.setStyleSheet("""
            QWidget#calculatorContentWidget, QWidget#calculatorMainCol,
            QWidget#calculatorHeaderBar, QWidget#calcMainPage,
            QStackedWidget#calcViewStack {
                background: transparent;
            }
        """)

    def apply_palette(self, palette: VitrePalette):
        # Resolve independent theme override
        override = self.settings_view.get_theme_override() if hasattr(self, "settings_view") else "system"
        if override == "dark":
            effective_pal = VitreTheme.palette(is_dark=True)
            is_dark = True
        elif override == "light":
            effective_pal = VitreTheme.palette(is_dark=False)
            is_dark = False
        else:
            effective_pal = palette
            is_dark = getattr(effective_pal, "is_dark", True)
            if callable(is_dark):
                is_dark = is_dark()

        self.set_theme(bool(is_dark))
        if hasattr(self, "settings_view") and self.settings_view:
            self.settings_view.apply_palette(effective_pal)

    def _on_theme_override_changed(self, mode_key: str):
        if mode_key == "dark":
            pal = VitreTheme.palette(is_dark=True)
        elif mode_key == "light":
            pal = VitreTheme.palette(is_dark=False)
        else:
            pal = VitreTheme.current()
        self.apply_palette(pal)


# Backward-compatibility alias
CalculatorContentWidget = CalculatorMainView

__all__ = ["CalculatorMainView", "CalculatorContentWidget"]
