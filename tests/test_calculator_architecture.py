# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Calculator Clean Architecture Verification.
Verifies the new modular architecture:
- data/models (HistoryItem serialization/deserialization)
- data/storage (HistoryStorage atomic JSON operations)
- controllers/calc_controller (Orchestration, event routing, persistence auto-sync)
- views/ (StandardCalculatorView, ScientificCalculatorView, CalculatorMainView)
- core/constants (Enumerations and layout metrics)
"""

import sys
import unittest
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_calculator.data.models import HistoryItem
from src.vitre_calculator.data.storage import HistoryStorage
from src.vitre_calculator.core import CalcMode, AngleMode, CalcEngine
from src.vitre_calculator.controllers import CalculatorController
from src.vitre_calculator.views import (
    StandardCalculatorView, ScientificCalculatorView, CalculatorMainView
)
from src.vitre_calculator.window import VitreCalculatorWindow


class TestCalculatorDataLayer(unittest.TestCase):
    """Tests the data models and storage layers."""

    def test_history_item_model(self):
        item = HistoryItem(expression="10 + 5", result="15", mode="normal", angle_mode="DEG")
        self.assertEqual(item.expression, "10 + 5")
        self.assertEqual(item.result, "15")
        self.assertTrue(bool(item.timestamp))

        d = item.to_dict()
        self.assertIsInstance(d, dict)
        self.assertEqual(d["expression"], "10 + 5")

        restored = HistoryItem.from_dict(d)
        self.assertEqual(restored.expression, item.expression)
        self.assertEqual(restored.result, item.result)
        self.assertEqual(restored.timestamp, item.timestamp)

    def test_history_storage_persistence(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "test_history.json"
            storage = HistoryStorage(file_path=file_path)

            self.assertEqual(storage.load(), [])

            items = [
                HistoryItem(expression="2 * 3", result="6"),
                HistoryItem(expression="10 / 2", result="5"),
            ]
            storage.save(items)
            self.assertTrue(file_path.exists())

            loaded = storage.load()
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0].expression, "2 * 3")
            self.assertEqual(loaded[1].result, "5")

            storage.clear()
            self.assertFalse(file_path.exists())
            self.assertEqual(storage.load(), [])


class TestCalculatorController(unittest.TestCase):
    """Tests the CalculatorController orchestrating engine and persistence."""

    def test_controller_calculation_and_auto_storage(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "calc_ctrl_test.json"
            storage = HistoryStorage(file_path=file_path)
            engine = CalcEngine()
            controller = CalculatorController(engine=engine, storage=storage)

            # Perform calculation: 25 + 5 = 30
            engine.input_digit("2")
            engine.input_digit("5")
            engine.input_operator("+")
            engine.input_digit("5")
            engine.calculate()

            self.assertEqual(engine.display_text, "30")

            # Check that storage was automatically updated
            stored = storage.load()
            self.assertEqual(len(stored), 1)
            self.assertEqual(stored[0].result, "30")

            # Test clear history
            controller.clear_history()
            self.assertEqual(len(engine.get_history()), 0)
            self.assertEqual(len(storage.load()), 0)

    def test_controller_mode_and_history_toggling(self):
        controller = CalculatorController()
        modes_emitted = []
        controller.mode_changed.connect(lambda m: modes_emitted.append(m))

        controller.set_mode(CalcMode.ADVANCED)
        self.assertEqual(controller.engine.calc_mode, CalcMode.ADVANCED)
        self.assertEqual(modes_emitted, [CalcMode.ADVANCED])

        self.assertFalse(controller.is_history_open())
        opened = controller.toggle_history()
        self.assertTrue(opened)
        self.assertTrue(controller.is_history_open())


class TestCalculatorViews(unittest.TestCase):
    """Tests the views layer."""

    def test_standard_view_instantiation(self):
        view = StandardCalculatorView()
        self.assertIsNotNone(view.display)
        self.assertIsNotNone(view.keypad)
        view.deleteLater()

    def test_scientific_view_instantiation(self):
        view = ScientificCalculatorView()
        self.assertIsNotNone(view.display)
        self.assertIsNotNone(view.keypad)
        view.deleteLater()

    def test_main_window_with_modular_architecture(self):
        win = VitreCalculatorWindow()
        self.assertIsInstance(win.content_widget, CalculatorMainView)
        self.assertIsInstance(win.controller, CalculatorController)

        # Mode switching through content_widget
        win.content_widget.set_mode(CalcMode.ADVANCED)
        self.assertEqual(win.controller.engine.calc_mode, CalcMode.ADVANCED)
        win.close()

    def test_calculator_non_maximizable_behavior(self):
        win = VitreCalculatorWindow()
        # Item 3 & 4: Maximizable must be False, button must be visible, but disabled and unclickable
        self.assertFalse(win.is_maximizable())
        self.assertFalse(win.header_bar.controls.btn_max.isHidden())
        self.assertFalse(win.header_bar.controls.btn_max.isEnabled())

        # Attempt to toggle maximize
        win._toggle_maximize()
        self.assertFalse(win.isMaximized())
        self.assertFalse(win._frosted_is_maximized())

        win.close()

    def test_calculator_mode_resize_and_keypad_constraints(self):
        win = VitreCalculatorWindow()
        win.show()

        # In standard mode
        win.content_widget.set_mode(CalcMode.NORMAL)
        self.assertEqual(win.content_widget.keypad.minimumWidth(), 300)

        # In scientific mode
        win.content_widget.set_mode(CalcMode.ADVANCED)
        self.assertEqual(win.content_widget.keypad.minimumWidth(), 560)
        self.assertGreaterEqual(win.minimumWidth(), 580)

        # Buttons must have minimum size defined to prevent shrinking
        btn = win.content_widget.keypad.std_layout.itemAtPosition(0, 0).widget()
        self.assertGreaterEqual(btn.minimumWidth(), 38)
        self.assertGreaterEqual(btn.minimumHeight(), 36)

        win.close()

    def test_empty_history_label_layout_and_height(self):
        """Verifies that the empty history label has sufficient height and doesn't get squeezed."""
        from src.vitre_calculator.widgets.history_panel import CalculatorHistoryPanel
        from PySide6.QtWidgets import QSizePolicy

        panel = CalculatorHistoryPanel(is_dark=True)
        panel.resize(260, 480)
        panel.show()
        app.processEvents()

        empty_lbl = panel.empty_lbl
        self.assertTrue(empty_lbl.wordWrap())
        self.assertGreaterEqual(empty_lbl.minimumHeight(), 40)
        self.assertEqual(empty_lbl.sizePolicy().horizontalPolicy(), QSizePolicy.Expanding)
        self.assertIsNotNone(panel.empty_icon)
        self.assertGreaterEqual(empty_lbl.height(), 40)
        self.assertGreaterEqual(empty_lbl.width(), 180)
        panel.close()

    def test_saved_history_restored_to_ui_on_startup(self):
        """Verifies that pre-existing saved history entries are loaded into the UI immediately on startup."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "startup_history.json"
            storage = HistoryStorage(file_path=file_path)
            storage.save([
                HistoryItem(expression="15 * 4", result="60", mode="normal"),
                HistoryItem(expression="sqrt(144)", result="12", mode="advanced")
            ])

            # Initialize controller and view simulating application launch
            controller = CalculatorController(storage=storage)
            view = CalculatorMainView(controller=controller)

            panel = view.history_panel
            # Empty widget must be hidden because history exists
            self.assertFalse(panel.empty_widget.isVisible())

            # Cards must be rendered in the list layout
            cards = [
                panel.list_layout.itemAt(i).widget()
                for i in range(panel.list_layout.count())
                if panel.list_layout.itemAt(i).widget() and panel.list_layout.itemAt(i).widget() != panel.empty_widget
            ]
            self.assertEqual(len(cards), 2)
            self.assertEqual(panel.list_view.count(), 2)
            self.assertEqual(cards[0].item["expression"], "15 * 4")
            self.assertEqual(cards[0].item["result"], "60")
            self.assertEqual(cards[1].item["expression"], "sqrt(144)")
            self.assertEqual(cards[1].item["result"], "12")

            view.deleteLater()


if __name__ == "__main__":
    unittest.main()
