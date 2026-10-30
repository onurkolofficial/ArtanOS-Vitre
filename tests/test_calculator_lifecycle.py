# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Calculator Lifecycle & Application Architecture Verification.
Verifies that:
- VitreCalculatorApp inherits from VitreApplication cleanly
- CLI argument parsing for custom --mode (normal, advanced) functions
- State saving/restoration preserves calculator mode, angle units, and history state
- Standalone VitreCalculatorWindow scaffold integrates with the application
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_calculator.app import VitreCalculatorApp
from src.vitre_calculator.window import VitreCalculatorWindow
from src.vitre_calculator.core import CalcMode, AngleMode, evaluate_expression


class TestVitreCalculatorApp(unittest.TestCase):
    """Verifies the architecture and lifecycle integration of VitreCalculatorApp."""

    def setUp(self):
        VitreCalculatorApp().settings.reset_to_defaults(auto_save=True)

    def test_calculator_app_instantiation(self):
        calc_app = VitreCalculatorApp()
        self.assertEqual(calc_app.app_id, "vitre-calculator")
        self.assertFalse(calc_app.single_instance_enabled)

    def test_cli_mode_parsing(self):
        calc_app = VitreCalculatorApp()
        args_normal = calc_app.parse_arguments(["vitre-calculator", "--mode", "normal"])
        self.assertEqual(args_normal.mode, "normal")

        args_adv = calc_app.parse_arguments(["vitre-calculator", "--mode", "advanced"])
        self.assertEqual(args_adv.mode, "advanced")

    def test_state_persistence(self):
        calc_app = VitreCalculatorApp()
        calc_app.settings.reset_to_defaults(auto_save=False)

        win = calc_app.create_main_window()
        self.assertIsInstance(win, VitreCalculatorWindow)
        calc_app.set_main_window(win)

        # Switch to advanced mode
        win.content_widget.set_mode(CalcMode.ADVANCED)
        win.content_widget.engine.angle_mode = AngleMode.RAD

        state = {}
        calc_app.on_save_state(state)
        self.assertEqual(state.get("mode"), CalcMode.ADVANCED)
        self.assertEqual(state.get("angle_mode"), AngleMode.RAD)

        # Restore in a fresh window
        win2 = calc_app.create_main_window()
        calc_app.set_main_window(win2)
        calc_app.on_restore_state(state)
        self.assertEqual(win2.content_widget.engine.calc_mode, CalcMode.ADVANCED)
        self.assertEqual(win2.content_widget.engine.angle_mode, AngleMode.RAD)

    def test_new_instance_mode_switch(self):
        calc_app = VitreCalculatorApp()
        win = calc_app.create_main_window()
        calc_app.set_main_window(win)

        win.content_widget.set_mode(CalcMode.NORMAL)
        self.assertEqual(win.content_widget.engine.calc_mode, CalcMode.NORMAL)

        # Simulate second instance sending "--mode", "advanced"
        calc_app.on_new_instance(["--mode", "advanced"], str(PROJECT_ROOT))
        self.assertEqual(win.content_widget.engine.calc_mode, CalcMode.ADVANCED)

    def test_direct_cli_calculation(self):
        from src.vitre_calculator.core import evaluate_expression
        # Test standard arithmetic with 'x' multiplication and parentheses
        self.assertEqual(evaluate_expression("(2x10)/4"), "5")
        self.assertEqual(evaluate_expression("2 * 10 / 4"), "5")
        self.assertEqual(evaluate_expression("2^8"), "256")
        self.assertEqual(evaluate_expression("15 + 5 * 2"), "25")
        with self.assertRaises(ZeroDivisionError):
            evaluate_expression("10 / 0")

    def test_vitre_ui_components_integration(self):
        """Verifies that Calculator uses authentic Vitre UI components throughout."""
        from src.vitre_ui import (
            VitreCard, VitreButton, VitreBadge, VitreSegmentedControl
        )
        calc_app = VitreCalculatorApp()
        win = calc_app.create_main_window()

        # 1. Header segmented switcher and buttons
        self.assertIsInstance(win.content_widget.mode_switcher, VitreSegmentedControl)
        self.assertIsInstance(win.content_widget.btn_history, VitreButton)

        # 2. Display uses VitreCard, VitreBadge, VitreButton
        display = win.content_widget.display
        self.assertIsInstance(display, VitreCard)
        self.assertIsInstance(display.mode_badge, VitreBadge)
        self.assertIsInstance(display.angle_btn, VitreBadge)
        self.assertIsInstance(display.memory_badge, VitreBadge)
        self.assertIsInstance(display.copy_btn, VitreButton)

        # 3. Keypad keys inherit from VitreButton
        keypad = win.content_widget.keypad
        self.assertIsInstance(keypad.btn_equals, VitreButton)
        self.assertIsInstance(keypad.mem_toolbar.btn_mc, VitreButton)
        self.assertEqual(keypad.btn_equals.variant, "primary")

        # 4. History panel uses VitreCard and VitreButton
        history_panel = win.content_widget.history_panel
        self.assertIsInstance(history_panel, VitreCard)
        self.assertIsInstance(history_panel.clear_btn, VitreButton)
        self.assertIsInstance(history_panel.close_btn, VitreButton)

        # 5. Interactive behavior: mode switching via segmented control
        win.content_widget.mode_switcher.set_current(CalcMode.ADVANCED)
        self.assertEqual(win.content_widget.engine.calc_mode, CalcMode.ADVANCED)
        self.assertFalse(display.angle_btn.isHidden())

        win.content_widget.mode_switcher.set_current(CalcMode.NORMAL)
        self.assertEqual(win.content_widget.engine.calc_mode, CalcMode.NORMAL)
        self.assertTrue(display.angle_btn.isHidden())

        # 6. Interactive behavior: Angle button click signal
        display.angle_btn.clicked.emit()
        self.assertEqual(win.content_widget.engine.angle_mode, AngleMode.RAD)
        display.angle_btn.clicked.emit()
        self.assertEqual(win.content_widget.engine.angle_mode, AngleMode.DEG)


if __name__ == "__main__":
    unittest.main()

