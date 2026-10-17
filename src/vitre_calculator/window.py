# -*- coding: utf-8 -*-
"""
Vitre Calculator - Main Window & Embedded Content Widget
Houses:
- Header toolbar with segmented Mode switcher (Standart / Bilimsel) and History toggle
- Frosted acrylic calculation display
- Responsive Standard & Scientific keypads
- Collapsible calculation history side drawer
- Standalone frameless window (VitreCalculatorWindow) and factory (create_calculator_widget)
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QSizePolicy, QApplication
)
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent, QMouseEvent, QIcon

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag
from src.vitre_shell.services.cursor_service import cursor_service

from .calc_engine import CalcEngine, CalcMode, AngleMode
from .display import CalculatorDisplayWidget
from .keypad import CalculatorKeypad
from .history_panel import CalculatorHistoryPanel


class CalculatorContentWidget(QWidget):
    """
    Core calculator widget for Vitre Calculator.
    Runs standalone inside VitreCalculatorWindow or embedded directly
    within the Vitre Desktop Window Manager.
    """
    mode_switched = Signal(str)  # ("normal" or "advanced")

    NORMAL_WIDTH = 370
    ADVANCED_WIDTH = 680
    BASE_HEIGHT = 560

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("calculatorContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._is_dark: bool = True
        self._detect_theme()

        self.engine = CalcEngine(self)
        self._history_open: bool = False

        self._init_ui()
        self._connect_signals()
        self.set_theme(self._is_dark)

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

        # Segmented Mode Switcher Container
        self.mode_container = QFrame(self.header_bar)
        self.mode_container.setObjectName("modeSegmentContainer")
        mode_layout = QHBoxLayout(self.mode_container)
        mode_layout.setContentsMargins(3, 3, 3, 3)
        mode_layout.setSpacing(2)

        self.btn_mode_normal = QPushButton(_("Standard"), self.mode_container)
        self.btn_mode_normal.setObjectName("btnModeNormal")
        self.btn_mode_normal.setCheckable(True)
        self.btn_mode_normal.setChecked(True)
        self.btn_mode_normal.setCursor(Qt.PointingHandCursor)
        self.btn_mode_normal.setFocusPolicy(Qt.NoFocus)
        self.btn_mode_normal.clicked.connect(lambda: self.set_mode(CalcMode.NORMAL))
        mode_layout.addWidget(self.btn_mode_normal)

        self.btn_mode_advanced = QPushButton(_("Scientific"), self.mode_container)
        self.btn_mode_advanced.setObjectName("btnModeAdvanced")
        self.btn_mode_advanced.setCheckable(True)
        self.btn_mode_advanced.setChecked(False)
        self.btn_mode_advanced.setCursor(Qt.PointingHandCursor)
        self.btn_mode_advanced.setFocusPolicy(Qt.NoFocus)
        self.btn_mode_advanced.clicked.connect(lambda: self.set_mode(CalcMode.ADVANCED))
        mode_layout.addWidget(self.btn_mode_advanced)

        header_layout.addWidget(self.mode_container)
        header_layout.addStretch(1)

        # History Drawer Toggle Button
        self.btn_history = QPushButton(self.header_bar)
        self.btn_history.setObjectName("btnHistoryToggle")
        self.btn_history.setFixedSize(32, 30)
        self.btn_history.setCursor(Qt.PointingHandCursor)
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
        self.history_panel.clear_requested.connect(self.engine.clear_history)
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

    # -------------------------------------------------------------------------
    # Mode & History Toggling
    # -------------------------------------------------------------------------
    def set_mode(self, mode: str):
        self.engine.calc_mode = mode
        is_adv = (mode == CalcMode.ADVANCED)
        self.btn_mode_normal.setChecked(not is_adv)
        self.btn_mode_advanced.setChecked(is_adv)

        self.display.set_mode(mode)
        self.keypad.set_mode(mode)
        self.mode_switched.emit(mode)

        # Update host window size if standalone
        win = self.window()
        if win and isinstance(win, VitreCalculatorWindow):
            win.adjust_mode_size(is_adv, self._history_open)

    def toggle_history(self):
        self._history_open = not self._history_open
        self.history_panel.setVisible(self._history_open)
        self.btn_history.setChecked(self._history_open)

        win = self.window()
        if win and isinstance(win, VitreCalculatorWindow):
            win.adjust_mode_size(self.engine.calc_mode == CalcMode.ADVANCED, self._history_open)

    # -------------------------------------------------------------------------
    # Keyboard Event Handler
    # -------------------------------------------------------------------------
    def keyPressEvent(self, event):
        key = event.key()
        text = event.text()
        modifiers = event.modifiers()

        # Shortcuts: Ctrl+C, Ctrl+V, Ctrl+H, Ctrl+M
        if modifiers & Qt.ControlModifier:
            if key == Qt.Key_C:
                self.display.copy_to_clipboard()
                event.accept()
                return
            elif key == Qt.Key_V:
                self._paste_from_clipboard()
                event.accept()
                return
            elif key == Qt.Key_H:
                self.toggle_history()
                event.accept()
                return
            elif key == Qt.Key_M:
                new_mode = CalcMode.NORMAL if self.engine.calc_mode == CalcMode.ADVANCED else CalcMode.ADVANCED
                self.set_mode(new_mode)
                event.accept()
                return

        # F2: Toggle Mode
        if key == Qt.Key_F2:
            new_mode = CalcMode.NORMAL if self.engine.calc_mode == CalcMode.ADVANCED else CalcMode.ADVANCED
            self.set_mode(new_mode)
            event.accept()
            return

        # Escape -> Clear All (C)
        if key == Qt.Key_Escape:
            self.engine.clear_all()
            event.accept()
            return

        # Delete -> Clear Entry (CE)
        if key == Qt.Key_Delete:
            self.engine.clear_entry()
            event.accept()
            return

        # Backspace -> Delete digit
        if key == Qt.Key_Backspace:
            self.engine.backspace()
            event.accept()
            return

        # Return / Enter / Equal -> Calculate (=)
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Equal):
            if text == "=" or key in (Qt.Key_Return, Qt.Key_Enter):
                self.engine.calculate()
                event.accept()
                return

        # Digits 0-9
        if key in (Qt.Key_0, Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_4,
                   Qt.Key_5, Qt.Key_6, Qt.Key_7, Qt.Key_8, Qt.Key_9):
            self.engine.input_digit(text)
            event.accept()
            return

        # Decimal separator
        if key in (Qt.Key_Period, Qt.Key_Comma) or text in (".", ","):
            self.engine.input_dot()
            event.accept()
            return

        # Basic Operators (+, -, *, /)
        if key == Qt.Key_Plus or text == "+":
            self.engine.input_operator("+")
            event.accept()
            return
        elif key == Qt.Key_Minus or text in ("-", "−"):
            self.engine.input_operator("-")
            event.accept()
            return
        elif key == Qt.Key_Asterisk or text in ("*", "×"):
            self.engine.input_operator("*")
            event.accept()
            return
        elif key == Qt.Key_Slash or text in ("/", "÷"):
            self.engine.input_operator("/")
            event.accept()
            return
        elif text == "%":
            self.engine.apply_percent()
            event.accept()
            return
        elif text == "^":
            self.engine.input_operator("^")
            event.accept()
            return
        elif text == "(":
            self.engine.input_parenthesis("(")
            event.accept()
            return
        elif text == ")":
            self.engine.input_parenthesis(")")
            event.accept()
            return

        super().keyPressEvent(event)

    def _paste_from_clipboard(self):
        text = QApplication.clipboard().text().strip()
        if not text:
            return
        # If numeric string, set directly
        try:
            float(text.replace(",", "."))
            self.engine._current_input = text.replace(",", ".")
            self.engine._just_calculated = False
            self.engine._is_error = False
            self.engine._emit_display_changed()
        except ValueError:
            pass

    # -------------------------------------------------------------------------
    # Theme Styling
    # -------------------------------------------------------------------------
    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        stroke = "#94a3b8" if is_dark else "#64748b"
        self.btn_history.setIcon(SvgIconHelper.icon("clock", stroke, 15))

        self.display.set_theme(is_dark)
        self.keypad.set_theme(is_dark)
        self.history_panel.set_theme(is_dark)

        if is_dark:
            self.setStyleSheet("""
                QWidget#calculatorContentWidget, QWidget#calculatorMainCol,
                QWidget#calculatorHeaderBar {
                    background: transparent;
                }
                QFrame#modeSegmentContainer {
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                }
                QPushButton#btnModeNormal, QPushButton#btnModeAdvanced {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    color: #94a3b8;
                    font-size: 12px;
                    font-weight: 600;
                    padding: 4px 12px;
                }
                QPushButton#btnModeNormal:hover, QPushButton#btnModeAdvanced:hover {
                    color: #f1f5f9;
                }
                QPushButton#btnModeNormal:checked, QPushButton#btnModeAdvanced:checked {
                    background: rgba(56, 189, 248, 0.18);
                    border-color: rgba(56, 189, 248, 0.35);
                    color: #38bdf8;
                    font-weight: 700;
                }
                QPushButton#btnHistoryToggle {
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 7px;
                }
                QPushButton#btnHistoryToggle:hover {
                    background: rgba(56, 189, 248, 0.16);
                    border-color: rgba(56, 189, 248, 0.35);
                }
                QPushButton#btnHistoryToggle:checked {
                    background: rgba(56, 189, 248, 0.22);
                    border-color: rgba(56, 189, 248, 0.45);
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget#calculatorContentWidget, QWidget#calculatorMainCol,
                QWidget#calculatorHeaderBar {
                    background: transparent;
                }
                QFrame#modeSegmentContainer {
                    background: rgba(0, 0, 0, 0.04);
                    border: 1px solid rgba(0, 0, 0, 0.08);
                    border-radius: 8px;
                }
                QPushButton#btnModeNormal, QPushButton#btnModeAdvanced {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    color: #64748b;
                    font-size: 12px;
                    font-weight: 600;
                    padding: 4px 12px;
                }
                QPushButton#btnModeNormal:hover, QPushButton#btnModeAdvanced:hover {
                    color: #0f172a;
                }
                QPushButton#btnModeNormal:checked, QPushButton#btnModeAdvanced:checked {
                    background: rgba(14, 165, 233, 0.14);
                    border-color: rgba(14, 165, 233, 0.30);
                    color: #0284c7;
                    font-weight: 700;
                }
                QPushButton#btnHistoryToggle {
                    background: rgba(0, 0, 0, 0.04);
                    border: 1px solid rgba(0, 0, 0, 0.08);
                    border-radius: 7px;
                }
                QPushButton#btnHistoryToggle:hover {
                    background: rgba(14, 165, 233, 0.12);
                    border-color: rgba(14, 165, 233, 0.30);
                }
                QPushButton#btnHistoryToggle:checked {
                    background: rgba(14, 165, 233, 0.18);
                    border-color: rgba(14, 165, 233, 0.40);
                }
            """)


# =============================================================================
# Custom Frosted Titlebar for Standalone Calculator Window
# =============================================================================
class _CalculatorTitleBar(QWidget):
    """Frosted glass custom titlebar with icon, app name, and window controls."""
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(38)
        self.setObjectName("calculatorTitleBar")

        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(12, 0, 8, 0)
        self.lay.setSpacing(8)

        # App Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("calculator", "#38bdf8", 18))
        self.lay.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        # App Title
        self.title_lbl = QLabel(_("Calculator") + " - Artan Linux", self)
        self.title_lbl.setObjectName("calcTitleLabel")
        self.lay.addWidget(self.title_lbl, 0, Qt.AlignVCenter)

        self.lay.addStretch(1)

        # Minimize Button
        self.btn_min = QPushButton(self)
        self.btn_min.setObjectName("titleBtnMin")
        self.btn_min.setFixedSize(26, 26)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#cbd5e1", 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.window.showMinimized)
        self.lay.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        # Close Button
        self.btn_close = QPushButton(self)
        self.btn_close.setObjectName("titleBtnClose")
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#cbd5e1", 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.window.close)
        self.lay.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self._drag_pos = None

        self.setStyleSheet("""
            QWidget#calculatorTitleBar {
                background: transparent;
                border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            }
            QLabel#calcTitleLabel {
                color: #e2e8f0;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#titleBtnMin, QPushButton#titleBtnClose {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
            }
            QPushButton#titleBtnMin:hover {
                background: rgba(255, 255, 255, 0.10);
            }
            QPushButton#titleBtnClose:hover {
                background: #ef4444;
            }
        """)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        win = self.window if not callable(self.window) else self.window()
        if win and hasattr(win, "show_window_context_menu"):
            win.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e):
        # The drag is driven by the compositor: on Wayland QWidget.move() is a
        # no-op, so moving the window ourselves never worked.
        if e.button() == Qt.LeftButton:
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)


# =============================================================================
# Standalone Frameless Window
# =============================================================================
class VitreCalculatorWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone desktop window hosting _CalculatorTitleBar and CalculatorContentWidget.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Calculator") + " - Artan Linux")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(CalculatorContentWidget.NORMAL_WIDTH, CalculatorContentWidget.BASE_HEIGHT)
        self.setMinimumSize(320, 480)

        self._init_ui()
        self.init_frosted_glass()
        # Title-bar drag is handed to the compositor (see window_move.py).
        install_titlebar_drag(self.titlebar)

    def _init_ui(self):
        central = QWidget(self)
        central.setObjectName("calcCentralWidget")
        # Must stay transparent: the frosted backdrop is painted by the
        # window, an opaque fill here would hide it.
        central.setStyleSheet("""
            QWidget#calcCentralWidget {
                background: transparent;
            }
        """)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.titlebar = _CalculatorTitleBar(self, central)
        layout.addWidget(self.titlebar)

        # Content Widget
        self.content_widget = CalculatorContentWidget(parent=central)
        layout.addWidget(self.content_widget, 1)

        try:
            enable_window_blur(self, "vitre-calculator")
        except Exception:
            pass

    def adjust_mode_size(self, is_advanced: bool, is_history_open: bool):
        """Dynamically adjusts window geometry when mode or history expands."""
        target_w = CalculatorContentWidget.ADVANCED_WIDTH if is_advanced else CalculatorContentWidget.NORMAL_WIDTH
        if is_history_open:
            target_w += 260

        current_geo = self.geometry()
        self.resize(target_w, current_geo.height())


def create_calculator_widget(theme=None) -> CalculatorContentWidget:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return CalculatorContentWidget(theme=theme)
