# -*- coding: utf-8 -*-
"""
Unit and integration tests for vitre-calculator (Hesap Makinesi).
Covers:
- Calculation engine (standard, scientific, trigonometry, powers, roots, factorials)
- Angle modes (DEG / RAD)
- Memory operations (MC, MR, M+, M-, MS)
- History recording, recalling, and clearing
- Display formatting and font autoscaling
- Keypad layout and mode toggling
- Content widget and standalone window creation
- Keyboard event routing
"""

import os
import sys
import unittest
from pathlib import Path

# Ensure application runs in offscreen/test mode
os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_calculator.calc_engine import CalcEngine, CalcMode, AngleMode
from src.vitre_calculator.display import CalculatorDisplayWidget
from src.vitre_calculator.history_panel import CalculatorHistoryPanel, HistoryItemWidget
from src.vitre_calculator.keypad import CalculatorKeypad, MemoryToolbar
from src.vitre_calculator.window import (
    CalculatorContentWidget, VitreCalculatorWindow, create_calculator_widget
)


class TestCalcEngine(unittest.TestCase):
    """Tests for core math engine, AST evaluation, precedence, and unary functions."""

    def setUp(self):
        self.engine = CalcEngine()

    def test_initial_state(self):
        self.assertEqual(self.engine.display_text, "0")
        self.assertEqual(self.engine.expression_text, "")
        self.assertFalse(self.engine.has_memory)
        self.assertEqual(self.engine.calc_mode, CalcMode.NORMAL)
        self.assertEqual(self.engine.angle_mode, AngleMode.DEG)

    def test_digit_and_dot_input(self):
        self.engine.input_digit("4")
        self.engine.input_digit("2")
        self.assertEqual(self.engine.display_text, "42")

        self.engine.input_dot()
        self.engine.input_digit("5")
        self.assertEqual(self.engine.display_text, "42.5")

        # Second dot must be ignored
        self.engine.input_dot()
        self.assertEqual(self.engine.display_text, "42.5")

    def test_backspace_and_negate(self):
        self.engine.input_digit("1")
        self.engine.input_digit("5")
        self.engine.negate()
        self.assertEqual(self.engine.display_text, "-15")
        self.engine.negate()
        self.assertEqual(self.engine.display_text, "15")

        self.engine.backspace()
        self.assertEqual(self.engine.display_text, "1")
        self.engine.backspace()
        self.assertEqual(self.engine.display_text, "0")

    def test_basic_arithmetic(self):
        # 12 + 8 = 20
        self.engine.input_digit("1")
        self.engine.input_digit("2")
        self.engine.input_operator("+")
        self.engine.input_digit("8")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "20")

        # 20 - 5 = 15
        self.engine.input_operator("-")
        self.engine.input_digit("5")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "15")

        # 15 * 3 = 45
        self.engine.input_operator("*")
        self.engine.input_digit("3")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "45")

        # 45 / 9 = 5
        self.engine.input_operator("/")
        self.engine.input_digit("9")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "5")

    def test_operator_precedence(self):
        # 5 + 3 * 2 = 11 (PEMDAS)
        self.engine.input_digit("5")
        self.engine.input_operator("+")
        self.engine.input_digit("3")
        self.engine.input_operator("*")
        self.engine.input_digit("2")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "11")

    def test_parentheses(self):
        # (5 + 3) * 2 = 16
        self.engine.input_parenthesis("(")
        self.engine.input_digit("5")
        self.engine.input_operator("+")
        self.engine.input_digit("3")
        self.engine.input_parenthesis(")")
        self.engine.input_operator("*")
        self.engine.input_digit("2")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "16")

        # Auto-closing parenthesis: (4 + 6 = 10
        self.engine.clear_all()
        self.engine.input_parenthesis("(")
        self.engine.input_digit("4")
        self.engine.input_operator("+")
        self.engine.input_digit("6")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "10")

    def test_power_and_modulo(self):
        # 2 ^ 4 = 16
        self.engine.input_digit("2")
        self.engine.input_operator("^")
        self.engine.input_digit("4")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "16")

        # 17 mod 5 = 2
        self.engine.clear_all()
        self.engine.input_digit("1")
        self.engine.input_digit("7")
        self.engine.input_operator("mod")
        self.engine.input_digit("5")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "2")

    def test_unary_powers_roots_factorial(self):
        # sqr(9) = 81
        self.engine.input_digit("9")
        self.engine.apply_unary("sqr")
        self.assertEqual(self.engine.display_text, "81")

        # sqrt(81) = 9
        self.engine.apply_unary("sqrt")
        self.assertEqual(self.engine.display_text, "9")

        # 1/x for 2 = 0.5
        self.engine.clear_all()
        self.engine.input_digit("2")
        self.engine.apply_unary("recip")
        self.assertEqual(self.engine.display_text, "0.5")

        # 5! = 120
        self.engine.clear_all()
        self.engine.input_digit("5")
        self.engine.apply_unary("fact")
        self.assertEqual(self.engine.display_text, "120")

    def test_trigonometry_deg_and_rad(self):
        # DEG mode: sin(30) = 0.5, cos(60) = 0.5, cos(90) = 0
        self.engine.angle_mode = AngleMode.DEG
        self.engine.input_digit("3")
        self.engine.input_digit("0")
        self.engine.apply_unary("sin")
        self.assertEqual(self.engine.display_text, "0.5")

        self.engine.clear_all()
        self.engine.input_digit("9")
        self.engine.input_digit("0")
        self.engine.apply_unary("cos")
        self.assertEqual(self.engine.display_text, "0")

        # RAD mode
        self.engine.angle_mode = AngleMode.RAD
        self.engine.clear_all()
        self.engine.input_digit("0")
        self.engine.apply_unary("sin")
        self.assertEqual(self.engine.display_text, "0")

    def test_logarithms_and_exponentials(self):
        # 10^3 = 1000
        self.engine.input_digit("3")
        self.engine.apply_unary("10^x")
        self.assertEqual(self.engine.display_text, "1000")

        # log10(1000) = 3
        self.engine.apply_unary("log")
        self.assertEqual(self.engine.display_text, "3")

    def test_constants(self):
        self.engine.input_constant("pi")
        self.assertTrue(self.engine.display_text.startswith("3.1415"))

        self.engine.clear_all()
        self.engine.input_constant("e")
        self.assertTrue(self.engine.display_text.startswith("2.7182"))

    def test_percent_calculation(self):
        # 100 + 10% = 110
        self.engine.input_digit("1")
        self.engine.input_digit("0")
        self.engine.input_digit("0")
        self.engine.input_operator("+")
        self.engine.input_digit("1")
        self.engine.input_digit("0")
        self.engine.apply_percent()
        self.assertEqual(self.engine.display_text, "10")
        self.engine.calculate()
        self.assertEqual(self.engine.display_text, "110")

    def test_division_by_zero_error(self):
        self.engine.input_digit("1")
        self.engine.input_digit("0")
        self.engine.input_operator("/")
        self.engine.input_digit("0")
        self.engine.calculate()
        self.assertTrue("zero" in self.engine.display_text.lower() or "sıfır" in self.engine.display_text.lower())

    def test_memory_operations(self):
        self.engine.input_digit("5")
        self.engine.input_digit("0")
        self.engine.memory_store()
        self.assertTrue(self.engine.has_memory)
        self.assertEqual(self.engine.memory_value, 50.0)

        self.engine.clear_all()
        self.engine.memory_recall()
        self.assertEqual(self.engine.display_text, "50")

        # M+ 25 -> 75
        self.engine.clear_all()
        self.engine.input_digit("2")
        self.engine.input_digit("5")
        self.engine.memory_add()
        self.assertEqual(self.engine.memory_value, 75.0)

        # M- 15 -> 60
        self.engine.clear_all()
        self.engine.input_digit("1")
        self.engine.input_digit("5")
        self.engine.memory_subtract()
        self.assertEqual(self.engine.memory_value, 60.0)

        # MC -> clear
        self.engine.memory_clear()
        self.assertFalse(self.engine.has_memory)
        self.assertEqual(self.engine.memory_value, 0.0)

    def test_history_recording(self):
        self.engine.input_digit("7")
        self.engine.input_operator("*")
        self.engine.input_digit("6")
        self.engine.calculate()

        history = self.engine.get_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["result"], "42")

        # Recall item
        self.engine.clear_all()
        self.engine.recall_history_item(history[0])
        self.assertEqual(self.engine.display_text, "42")

        # Clear history
        self.engine.clear_history()
        self.assertEqual(len(self.engine.get_history()), 0)


class TestCalculatorWidgets(unittest.TestCase):
    """Tests for UI components: display, keypad, history panel, and content widget."""

    def test_display_widget(self):
        display = CalculatorDisplayWidget(is_dark=True)
        display.update_display("123456", "100 + 200 =")
        self.assertEqual(display.result_lbl.text(), "123456")
        self.assertEqual(display.expression_lbl.text(), "100 + 200 =")

        # Test autoscale
        display._adjust_font_size("1234567890123456789012345")
        self.assertLessEqual(display.result_lbl.font().pointSize(), 20)

        # Test mode toggle
        display.show()
        display.set_mode(CalcMode.ADVANCED)
        self.assertTrue(display.angle_btn.isVisible())
        display.set_mode(CalcMode.NORMAL)
        self.assertFalse(display.angle_btn.isVisible())

    def test_history_panel(self):
        panel = CalculatorHistoryPanel(is_dark=True)
        panel.show()
        self.assertTrue(panel.empty_widget.isVisible())

        items = [{"timestamp": "12:00:00", "mode": "normal", "expression": "2 + 2", "result": "4"}]
        panel.update_history(items)
        self.assertFalse(panel.empty_widget.isVisible())
        self.assertTrue(panel.clear_btn.isEnabled())

    def test_content_widget_and_mode_switching(self):
        cw = CalculatorContentWidget()
        cw.show()
        self.assertEqual(cw.engine.calc_mode, CalcMode.NORMAL)
        self.assertFalse(cw.keypad.sci_pane.isVisible())

        # Switch to advanced
        cw.set_mode(CalcMode.ADVANCED)
        self.assertEqual(cw.engine.calc_mode, CalcMode.ADVANCED)
        self.assertTrue(cw.keypad.sci_pane.isVisible())

        # Switch back to normal
        cw.set_mode(CalcMode.NORMAL)
        self.assertEqual(cw.engine.calc_mode, CalcMode.NORMAL)
        self.assertFalse(cw.keypad.sci_pane.isVisible())

    def test_keyboard_event_routing(self):
        cw = CalculatorContentWidget()

        # Simulate typing '8'
        event_8 = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_8, Qt.NoModifier, "8")
        cw.keyPressEvent(event_8)
        self.assertEqual(cw.display.result_lbl.text(), "8")

        # Simulate typing '+'
        event_plus = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Plus, Qt.NoModifier, "+")
        cw.keyPressEvent(event_plus)

        # Simulate typing '2'
        event_2 = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_2, Qt.NoModifier, "2")
        cw.keyPressEvent(event_2)
        self.assertEqual(cw.display.result_lbl.text(), "2")

        # Simulate pressing Enter (=)
        event_enter = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Return, Qt.NoModifier, "\r")
        cw.keyPressEvent(event_enter)
        self.assertEqual(cw.display.result_lbl.text(), "10")

    def test_standalone_window_and_factory(self):
        # Factory
        embedded = create_calculator_widget()
        self.assertIsInstance(embedded, CalculatorContentWidget)

        # Standalone Window
        win = VitreCalculatorWindow()
        self.assertIsNotNone(win.centralWidget())
        self.assertIsNotNone(win.titlebar)
        self.assertTrue("Calculator" in win.windowTitle() or "Hesap" in win.windowTitle())


if __name__ == "__main__":
    unittest.main()
