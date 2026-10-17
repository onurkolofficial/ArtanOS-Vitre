# -*- coding: utf-8 -*-
"""
Vitre Calculator - Keypad Widgets
Supports:
- Memory toolbar (MC, MR, M+, M-, MS) with active/inactive state styling
- Standard 4x6 keypad grid (Normal mode)
- Extended dual-pane 5x6 + 4x6 scientific keypad grid (Advanced mode)
- Dynamic hover, click feedback, and rich frosted acrylic glass styling
"""

from typing import Optional, Callable
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QGridLayout, QHBoxLayout, QVBoxLayout, QPushButton, QFrame, QSizePolicy
)
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.i18n import _
from src.vitre_ui import QVitreButton, SvgIconHelper
from ..core.calc_engine import CalcEngine, CalcMode


class CalcButton(QVitreButton):
    """Frosted acrylic calculator key built on QVitreButton."""
    def __init__(self, text: str, btn_type: str = "digit", parent=None):
        variant_map = {
            "digit": "secondary",
            "operator": "accent",
            "equals": "primary",
            "action": "danger",
            "sci": "ghost",
            "mem": "ghost",
        }
        variant = variant_map.get(btn_type, "secondary")
        super().__init__(text, parent=parent, variant=variant, size="expand", radius=8.0)
        self.btn_type = btn_type
        self.setObjectName(f"calcBtn_{btn_type}")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.NoFocus)

        font = self.font()
        if btn_type in ("digit", "operator"):
            font.setPointSize(16)
            font.setBold(True)
        elif btn_type == "equals":
            font.setPointSize(18)
            font.setBold(True)
        elif btn_type == "action":
            font.setPointSize(13)
            font.setBold(True)
        elif btn_type == "sci":
            font.setPointSize(11)
            font.setBold(False)
        self.setFont(font)
        min_w = 42 if btn_type != "sci" else 38
        self.setMinimumSize(min_w, 36)


class MemoryToolbar(QFrame):
    """Compact acrylic toolbar for MC, MR, M+, M-, MS memory operations."""
    mc_clicked = Signal()
    mr_clicked = Signal()
    m_plus_clicked = Signal()
    m_minus_clicked = Signal()
    ms_clicked = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self._is_dark = is_dark
        self.setObjectName("calculatorMemoryToolbar")
        self.setFixedHeight(34)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(6)

        self.btn_mc = QVitreButton("MC", self, variant="ghost", size="sm")
        self.btn_mc.setToolTip(_("Clear Memory (MC)"))
        self.btn_mc.clicked.connect(self.mc_clicked.emit)

        self.btn_mr = QVitreButton("MR", self, variant="ghost", size="sm")
        self.btn_mr.setToolTip(_("Recall Memory (MR)"))
        self.btn_mr.clicked.connect(self.mr_clicked.emit)

        self.btn_m_plus = QVitreButton("M+", self, variant="ghost", size="sm")
        self.btn_m_plus.setToolTip(_("Memory Add (M+)"))
        self.btn_m_plus.clicked.connect(self.m_plus_clicked.emit)

        self.btn_m_minus = QVitreButton("M−", self, variant="ghost", size="sm")
        self.btn_m_minus.setToolTip(_("Memory Subtract (M-)"))
        self.btn_m_minus.clicked.connect(self.m_minus_clicked.emit)

        self.btn_ms = QVitreButton("MS", self, variant="ghost", size="sm")
        self.btn_ms.setToolTip(_("Store in Memory (MS)"))
        self.btn_ms.clicked.connect(self.ms_clicked.emit)

        self._buttons = [self.btn_mc, self.btn_mr, self.btn_m_plus, self.btn_m_minus, self.btn_ms]
        for btn in self._buttons:
            btn.setObjectName("calcMemBtn")
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            btn.setFocusPolicy(Qt.NoFocus)
            layout.addWidget(btn)

        self.set_memory_active(False)
        self.set_theme(self._is_dark)

    def set_memory_active(self, active: bool):
        self.btn_mc.setEnabled(active)
        self.btn_mr.setEnabled(active)

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        if is_dark:
            self.setStyleSheet("""
                QFrame#calculatorMemoryToolbar {
                    background: transparent;
                }
                QPushButton#calcMemBtn {
                    background: transparent;
                    color: #94a3b8;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: 700;
                    padding: 3px 0px;
                }
                QPushButton#calcMemBtn:hover:enabled {
                    background: rgba(255, 255, 255, 0.08);
                    border-color: rgba(255, 255, 255, 0.12);
                    color: #f1f5f9;
                }
                QPushButton#calcMemBtn:pressed:enabled {
                    background: rgba(255, 255, 255, 0.14);
                }
                QPushButton#calcMemBtn:disabled {
                    color: #475569;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#calculatorMemoryToolbar {
                    background: transparent;
                }
                QPushButton#calcMemBtn {
                    background: transparent;
                    color: #64748b;
                    border: 1px solid transparent;
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: 700;
                    padding: 3px 0px;
                }
                QPushButton#calcMemBtn:hover:enabled {
                    background: rgba(0, 0, 0, 0.05);
                    border-color: rgba(0, 0, 0, 0.08);
                    color: #0f172a;
                }
                QPushButton#calcMemBtn:pressed:enabled {
                    background: rgba(0, 0, 0, 0.09);
                }
                QPushButton#calcMemBtn:disabled {
                    color: #cbd5e1;
                }
            """)


class CalculatorKeypad(QWidget):
    """
    Main keypad container supporting seamless toggle between Normal and Advanced mode.
    """
    def __init__(self, engine: CalcEngine, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.engine = engine
        self._is_dark = is_dark
        self.setObjectName("calculatorKeypad")

        self._init_ui()
        self.set_theme(self._is_dark)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(6)

        # 1. Memory Toolbar
        self.mem_bar = MemoryToolbar(is_dark=self._is_dark, parent=self)
        self.mem_bar.mc_clicked.connect(self.engine.memory_clear)
        self.mem_bar.mr_clicked.connect(self.engine.memory_recall)
        self.mem_bar.m_plus_clicked.connect(self.engine.memory_add)
        self.mem_bar.m_minus_clicked.connect(self.engine.memory_subtract)
        self.mem_bar.ms_clicked.connect(self.engine.memory_store)
        self.mem_toolbar = self.mem_bar
        root_layout.addWidget(self.mem_bar)

        # 2. Keypad container (holds Scientific pane on left, Standard pane on right)
        self.panes_container = QWidget(self)
        self.panes_container.setObjectName("keypadPanesContainer")
        self.panes_layout = QHBoxLayout(self.panes_container)
        self.panes_layout.setContentsMargins(0, 0, 0, 0)
        self.panes_layout.setSpacing(8)

        # Scientific Pane (visible only in Advanced Mode)
        self.sci_pane = QWidget(self.panes_container)
        self.sci_pane.setObjectName("scientificPane")
        self.sci_layout = QGridLayout(self.sci_pane)
        self.sci_layout.setContentsMargins(0, 0, 0, 0)
        self.sci_layout.setSpacing(6)
        self._build_scientific_grid()
        self.panes_layout.addWidget(self.sci_pane, 5)

        # Standard Numpad Pane (always visible)
        self.standard_pane = QWidget(self.panes_container)
        self.standard_pane.setObjectName("standardPane")
        self.std_layout = QGridLayout(self.standard_pane)
        self.std_layout.setContentsMargins(0, 0, 0, 0)
        self.std_layout.setSpacing(6)
        self._build_standard_grid()
        self.panes_layout.addWidget(self.standard_pane, 4)

        root_layout.addWidget(self.panes_container, 1)

        # Connect engine memory signals to update memory bar
        self.engine.memory_changed.connect(lambda has_mem, val: self.mem_bar.set_memory_active(has_mem))

    # -------------------------------------------------------------------------
    # Standard Grid (Normal Mode)
    # -------------------------------------------------------------------------
    def _build_standard_grid(self):
        # Row 0: %, CE, C, ⌫
        self._add_button(self.std_layout, "%", "operator", 0, 0, lambda: self.engine.apply_percent())
        self._add_button(self.std_layout, "CE", "action", 0, 1, lambda: self.engine.clear_entry())
        self._add_button(self.std_layout, "C", "action", 0, 2, lambda: self.engine.clear_all())
        self._add_button(self.std_layout, "⌫", "action", 0, 3, lambda: self.engine.backspace())

        # Row 1: 1/x, x², √x, ÷
        self._add_button(self.std_layout, "1/x", "sci", 1, 0, lambda: self.engine.apply_unary("recip"))
        self._add_button(self.std_layout, "x²", "sci", 1, 1, lambda: self.engine.apply_unary("sqr"))
        self._add_button(self.std_layout, "√x", "sci", 1, 2, lambda: self.engine.apply_unary("sqrt"))
        self._add_button(self.std_layout, "÷", "operator", 1, 3, lambda: self.engine.input_operator("/"))

        # Row 2: 7, 8, 9, ×
        self._add_button(self.std_layout, "7", "digit", 2, 0, lambda: self.engine.input_digit("7"))
        self._add_button(self.std_layout, "8", "digit", 2, 1, lambda: self.engine.input_digit("8"))
        self._add_button(self.std_layout, "9", "digit", 2, 2, lambda: self.engine.input_digit("9"))
        self._add_button(self.std_layout, "×", "operator", 2, 3, lambda: self.engine.input_operator("*"))

        # Row 3: 4, 5, 6, −
        self._add_button(self.std_layout, "4", "digit", 3, 0, lambda: self.engine.input_digit("4"))
        self._add_button(self.std_layout, "5", "digit", 3, 1, lambda: self.engine.input_digit("5"))
        self._add_button(self.std_layout, "6", "digit", 3, 2, lambda: self.engine.input_digit("6"))
        self._add_button(self.std_layout, "−", "operator", 3, 3, lambda: self.engine.input_operator("-"))

        # Row 4: 1, 2, 3, +
        self._add_button(self.std_layout, "1", "digit", 4, 0, lambda: self.engine.input_digit("1"))
        self._add_button(self.std_layout, "2", "digit", 4, 1, lambda: self.engine.input_digit("2"))
        self._add_button(self.std_layout, "3", "digit", 4, 2, lambda: self.engine.input_digit("3"))
        self._add_button(self.std_layout, "+", "operator", 4, 3, lambda: self.engine.input_operator("+"))

        # Row 5: ±, 0, ., =
        self._add_button(self.std_layout, "±", "digit", 5, 0, lambda: self.engine.negate())
        self._add_button(self.std_layout, "0", "digit", 5, 1, lambda: self.engine.input_digit("0"))
        self._add_button(self.std_layout, ".", "digit", 5, 2, lambda: self.engine.input_dot())
        self._add_button(self.std_layout, "=", "equals", 5, 3, lambda: self.engine.calculate())

    # -------------------------------------------------------------------------
    # Scientific Grid (Advanced Mode)
    # -------------------------------------------------------------------------
    def _build_scientific_grid(self):
        # Row 0: π, e, φ, Rand, |x|
        self._add_button(self.sci_layout, "π", "sci", 0, 0, lambda: self.engine.input_constant("pi"))
        self._add_button(self.sci_layout, "e", "sci", 0, 1, lambda: self.engine.input_constant("e"))
        self._add_button(self.sci_layout, "φ", "sci", 0, 2, lambda: self.engine.input_constant("phi"))
        self._add_button(self.sci_layout, "Rand", "sci", 0, 3, lambda: self.engine.input_constant("rand"))
        self._add_button(self.sci_layout, "|x|", "sci", 0, 4, lambda: self.engine.apply_unary("abs"))

        # Row 1: sin, cos, tan, xʸ, x!
        self._add_button(self.sci_layout, "sin", "sci", 1, 0, lambda: self.engine.apply_unary("sin"))
        self._add_button(self.sci_layout, "cos", "sci", 1, 1, lambda: self.engine.apply_unary("cos"))
        self._add_button(self.sci_layout, "tan", "sci", 1, 2, lambda: self.engine.apply_unary("tan"))
        self._add_button(self.sci_layout, "xʸ", "sci", 1, 3, lambda: self.engine.input_operator("^"))
        self._add_button(self.sci_layout, "n!", "sci", 1, 4, lambda: self.engine.apply_unary("fact"))

        # Row 2: asin, acos, atan, 10ˣ, log
        self._add_button(self.sci_layout, "sin⁻¹", "sci", 2, 0, lambda: self.engine.apply_unary("asin"))
        self._add_button(self.sci_layout, "cos⁻¹", "sci", 2, 1, lambda: self.engine.apply_unary("acos"))
        self._add_button(self.sci_layout, "tan⁻¹", "sci", 2, 2, lambda: self.engine.apply_unary("atan"))
        self._add_button(self.sci_layout, "10ˣ", "sci", 2, 3, lambda: self.engine.apply_unary("ten_pow"))
        self._add_button(self.sci_layout, "log", "sci", 2, 4, lambda: self.engine.apply_unary("log10"))

        # Row 3: sinh, cosh, tanh, eˣ, ln
        self._add_button(self.sci_layout, "sinh", "sci", 3, 0, lambda: self.engine.apply_unary("sinh"))
        self._add_button(self.sci_layout, "cosh", "sci", 3, 1, lambda: self.engine.apply_unary("cosh"))
        self._add_button(self.sci_layout, "tanh", "sci", 3, 2, lambda: self.engine.apply_unary("tanh"))
        self._add_button(self.sci_layout, "eˣ", "sci", 3, 3, lambda: self.engine.apply_unary("exp"))
        self._add_button(self.sci_layout, "ln", "sci", 3, 4, lambda: self.engine.apply_unary("ln"))

        # Row 4: x³, ³√x, 2ˣ, log₂, mod
        self._add_button(self.sci_layout, "x³", "sci", 4, 0, lambda: self.engine.apply_unary("cube"))
        self._add_button(self.sci_layout, "³√x", "sci", 4, 1, lambda: self.engine.apply_unary("cbrt"))
        self._add_button(self.sci_layout, "2ˣ", "sci", 4, 2, lambda: self.engine.apply_unary("two_pow"))
        self._add_button(self.sci_layout, "log₂", "sci", 4, 3, lambda: self.engine.apply_unary("log2"))
        self._add_button(self.sci_layout, "mod", "sci", 4, 4, lambda: self.engine.input_operator("mod"))

        # Row 5: (, ), DEG/RAD, exp, 00
        self._add_button(self.sci_layout, "(", "sci", 5, 0, lambda: self.engine.input_parenthesis("("))
        self._add_button(self.sci_layout, ")", "sci", 5, 1, lambda: self.engine.input_parenthesis(")"))
        self._add_button(self.sci_layout, "DEG/RAD", "sci", 5, 2, lambda: self.engine.toggle_angle_mode())
        self._add_button(self.sci_layout, "EXP", "sci", 5, 3, lambda: self._input_scientific_exp())
        self._add_button(self.sci_layout, "00", "digit", 5, 4, lambda: self._input_double_zero())

    def _add_button(self, layout: QGridLayout, text: str, btn_type: str, row: int, col: int, callback: Callable) -> CalcButton:
        btn = CalcButton(text, btn_type=btn_type, parent=self)
        btn.clicked.connect(callback)
        layout.addWidget(btn, row, col)
        if text == "=":
            self.btn_equals = btn
        return btn

    def _input_scientific_exp(self):
        """Inject scientific E exponent notation (e.g. 1e+)."""
        curr = self.engine.display_text
        if curr and "e" not in curr.lower() and not self.engine._is_error:
            self.engine._current_input += "e+"
            self.engine._emit_display_changed()

    def _input_double_zero(self):
        self.engine.input_digit("0")
        self.engine.input_digit("0")

    # -------------------------------------------------------------------------
    # Mode & Theme Toggling
    # -------------------------------------------------------------------------
    def set_mode(self, mode: str):
        if mode == CalcMode.ADVANCED:
            self.sci_pane.setVisible(True)
            self.setMinimumWidth(560)
        else:
            self.sci_pane.setVisible(False)
            self.setMinimumWidth(300)

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.mem_bar.set_theme(is_dark)

        if is_dark:
            self.setStyleSheet("""
                QWidget#calculatorKeypad, QWidget#keypadPanesContainer,
                QWidget#scientificPane, QWidget#standardPane {
                    background: transparent;
                }
                /* Standard Digits */
                QPushButton#calcBtn_digit {
                    background: rgba(255, 255, 255, 0.05);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 9px;
                    color: #f8fafc;
                    font-size: 17px;
                    font-weight: 600;
                    min-height: 40px;
                }
                QPushButton#calcBtn_digit:hover {
                    background: rgba(255, 255, 255, 0.12);
                    border-color: rgba(255, 255, 255, 0.18);
                    color: #ffffff;
                }
                QPushButton#calcBtn_digit:pressed {
                    background: rgba(255, 255, 255, 0.18);
                }

                /* Operators (+, -, *, /, %) */
                QPushButton#calcBtn_operator {
                    background: rgba(56, 189, 248, 0.10);
                    border: 1px solid rgba(56, 189, 248, 0.22);
                    border-radius: 9px;
                    color: #38bdf8;
                    font-size: 19px;
                    font-weight: 700;
                    min-height: 40px;
                }
                QPushButton#calcBtn_operator:hover {
                    background: rgba(56, 189, 248, 0.22);
                    border-color: rgba(56, 189, 248, 0.40);
                    color: #7dd3fc;
                }
                QPushButton#calcBtn_operator:pressed {
                    background: rgba(56, 189, 248, 0.32);
                }

                /* Equals (=) */
                QPushButton#calcBtn_equals {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0ea5e9, stop:1 #0284c7);
                    border: 1px solid #38bdf8;
                    border-radius: 9px;
                    color: #ffffff;
                    font-size: 20px;
                    font-weight: 800;
                    min-height: 40px;
                }
                QPushButton#calcBtn_equals:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #38bdf8, stop:1 #0ea5e9);
                    border-color: #7dd3fc;
                }
                QPushButton#calcBtn_equals:pressed {
                    background: #0369a1;
                }

                /* Action Keys (C, CE, Backspace) */
                QPushButton#calcBtn_action {
                    background: rgba(239, 68, 68, 0.08);
                    border: 1px solid rgba(239, 68, 68, 0.18);
                    border-radius: 9px;
                    color: #f87171;
                    font-size: 15px;
                    font-weight: 700;
                    min-height: 40px;
                }
                QPushButton#calcBtn_action:hover {
                    background: rgba(239, 68, 68, 0.18);
                    border-color: rgba(239, 68, 68, 0.35);
                    color: #fca5a5;
                }
                QPushButton#calcBtn_action:pressed {
                    background: rgba(239, 68, 68, 0.28);
                }

                /* Scientific Keys (sin, cos, ln, x^y...) */
                QPushButton#calcBtn_sci {
                    background: rgba(30, 41, 59, 0.65);
                    border: 1px solid rgba(255, 255, 255, 0.07);
                    border-radius: 9px;
                    color: #cbd5e1;
                    font-size: 13px;
                    font-weight: 600;
                    min-height: 40px;
                }
                QPushButton#calcBtn_sci:hover {
                    background: rgba(51, 65, 85, 0.85);
                    border-color: rgba(56, 189, 248, 0.35);
                    color: #f8fafc;
                }
                QPushButton#calcBtn_sci:pressed {
                    background: rgba(71, 85, 105, 0.95);
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget#calculatorKeypad, QWidget#keypadPanesContainer,
                QWidget#scientificPane, QWidget#standardPane {
                    background: transparent;
                }
                /* Standard Digits */
                QPushButton#calcBtn_digit {
                    background: rgba(255, 255, 255, 0.90);
                    border: 1px solid rgba(0, 0, 0, 0.08);
                    border-radius: 9px;
                    color: #0f172a;
                    font-size: 17px;
                    font-weight: 600;
                    min-height: 40px;
                }
                QPushButton#calcBtn_digit:hover {
                    background: #ffffff;
                    border-color: rgba(0, 0, 0, 0.14);
                }
                QPushButton#calcBtn_digit:pressed {
                    background: #e2e8f0;
                }

                /* Operators (+, -, *, /, %) */
                QPushButton#calcBtn_operator {
                    background: rgba(14, 165, 233, 0.10);
                    border: 1px solid rgba(14, 165, 233, 0.22);
                    border-radius: 9px;
                    color: #0284c7;
                    font-size: 19px;
                    font-weight: 700;
                    min-height: 40px;
                }
                QPushButton#calcBtn_operator:hover {
                    background: rgba(14, 165, 233, 0.20);
                    border-color: rgba(14, 165, 233, 0.35);
                    color: #0369a1;
                }
                QPushButton#calcBtn_operator:pressed {
                    background: rgba(14, 165, 233, 0.30);
                }

                /* Equals (=) */
                QPushButton#calcBtn_equals {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0ea5e9, stop:1 #0284c7);
                    border: 1px solid #0284c7;
                    border-radius: 9px;
                    color: #ffffff;
                    font-size: 20px;
                    font-weight: 800;
                    min-height: 40px;
                }
                QPushButton#calcBtn_equals:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #38bdf8, stop:1 #0ea5e9);
                }
                QPushButton#calcBtn_equals:pressed {
                    background: #0369a1;
                }

                /* Action Keys (C, CE, Backspace) */
                QPushButton#calcBtn_action {
                    background: rgba(239, 68, 68, 0.08);
                    border: 1px solid rgba(239, 68, 68, 0.18);
                    border-radius: 9px;
                    color: #dc2626;
                    font-size: 15px;
                    font-weight: 700;
                    min-height: 40px;
                }
                QPushButton#calcBtn_action:hover {
                    background: rgba(239, 68, 68, 0.16);
                    border-color: rgba(239, 68, 68, 0.30);
                }
                QPushButton#calcBtn_action:pressed {
                    background: rgba(239, 68, 68, 0.25);
                }

                /* Scientific Keys */
                QPushButton#calcBtn_sci {
                    background: rgba(241, 245, 249, 0.85);
                    border: 1px solid rgba(0, 0, 0, 0.07);
                    border-radius: 9px;
                    color: #334155;
                    font-size: 13px;
                    font-weight: 600;
                    min-height: 40px;
                }
                QPushButton#calcBtn_sci:hover {
                    background: #ffffff;
                    border-color: rgba(14, 165, 233, 0.35);
                    color: #0284c7;
                }
                QPushButton#calcBtn_sci:pressed {
                    background: #cbd5e1;
                }
            """)
