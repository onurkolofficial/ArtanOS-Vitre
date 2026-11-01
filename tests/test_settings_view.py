# -*- coding: utf-8 -*-
"""
Test Suite: Inline Settings Views and Independent Theme Architecture
Validates the in-app inline settings workflow across:
- Calculator (src.vitre_calculator.views.settings_view)
- Notepad (src.vitre_notepad.views.settings_view)
- Clock (src.vitre_clock.views.settings_view)
And validates the new components architecture for Notepad.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QKeyEvent, QKeySequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import VitreTheme, VitreCard, VitreSegmentedControl
from src.vitre_calculator.views import CalculatorMainView, CalculatorSettingsView
from src.vitre_notepad.views import NotepadMainView, NotepadSettingsView
from src.vitre_clock.views import ClockMainView, ClockSettingsView
from src.vitre_clock.core.constants import TAB_CLOCK, TAB_ALARM


class TestCalculatorSettingsView(unittest.TestCase):
    """Tests the inline CalculatorSettingsView and CalculatorMainView integration."""

    def setUp(self):
        self.calc_view = CalculatorMainView()
        self.settings = self.calc_view.settings_view

    def tearDown(self):
        self.settings._settings.set("appearance.theme_override", "system")
        self.calc_view.deleteLater()

    def test_settings_components_exist(self):
        """Verifies cards, back button, theme switcher, and about section exist."""
        self.assertIsInstance(self.settings.card_theme, VitreCard)
        self.assertIsInstance(self.settings.card_calc, VitreCard)
        self.assertIsInstance(self.settings.card_about, VitreCard)
        self.assertIsInstance(self.settings.theme_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.mode_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.angle_switcher, VitreSegmentedControl)
        self.assertEqual(self.settings.btn_back.text(), "Geri")

    def test_inline_view_swapping(self):
        """CalculatorMainView flips between calculator page and settings view without popup dialogs."""
        self.assertFalse(self.calc_view.is_settings_open())
        self.assertEqual(self.calc_view.view_stack.currentWidget(), self.calc_view.calc_page)

        # Show settings
        self.calc_view.show_settings()
        self.assertTrue(self.calc_view.is_settings_open())
        self.assertEqual(self.calc_view.view_stack.currentWidget(), self.settings)

        # Back requested restores calculation page
        self.settings.back_requested.emit()
        self.assertFalse(self.calc_view.is_settings_open())
        self.assertEqual(self.calc_view.view_stack.currentWidget(), self.calc_view.calc_page)

        # Toggle settings
        self.calc_view.toggle_settings()
        self.assertTrue(self.calc_view.is_settings_open())
        self.calc_view.toggle_settings()
        self.assertFalse(self.calc_view.is_settings_open())

    def test_theme_override_signal_and_persistence(self):
        """Theme override changes emit signal and update persistent settings."""
        emitted_modes = []
        self.settings.theme_override_changed.connect(emitted_modes.append)

        # Switch to dark
        self.settings.theme_switcher.set_current("dark")
        self.assertIn("dark", emitted_modes)
        self.assertEqual(self.settings.get_theme_override(), "dark")

        # Switch to light
        self.settings.theme_switcher.set_current("light")
        self.assertIn("light", emitted_modes)
        self.assertEqual(self.settings.get_theme_override(), "light")

        # Reset to system
        self.settings.theme_switcher.set_current("system")
        self.assertEqual(self.settings.get_theme_override(), "system")

    def test_apply_palette_transitions(self):
        """Settings view and main view smoothly update on light and dark palettes."""
        dark_pal = VitreTheme.palette(is_dark=True)
        light_pal = VitreTheme.palette(is_dark=False)

        self.calc_view.apply_palette(dark_pal)
        self.settings.apply_palette(dark_pal)
        self.calc_view.apply_palette(light_pal)
        self.settings.apply_palette(light_pal)


class TestNotepadSettingsView(unittest.TestCase):
    """Tests the inline NotepadSettingsView and NotepadMainView integration."""

    def setUp(self):
        self.notepad_view = NotepadMainView()
        self.settings = self.notepad_view.settings_view

    def tearDown(self):
        self.settings._settings.set("appearance.theme_override", "system")
        self.notepad_view.deleteLater()

    def test_settings_components_exist(self):
        """Verifies cards, back button, theme switcher, and about section exist."""
        self.assertIsInstance(self.settings.card_theme, VitreCard)
        self.assertIsInstance(self.settings.card_editor, VitreCard)
        self.assertIsInstance(self.settings.card_about, VitreCard)
        self.assertIsInstance(self.settings.theme_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.wrap_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.size_switcher, VitreSegmentedControl)
        self.assertEqual(self.settings.btn_back.text(), "Belgeye Dön")

    def test_inline_view_swapping(self):
        """NotepadMainView flips between document editor and settings view."""
        self.assertFalse(self.notepad_view.is_settings_open())
        self.assertEqual(self.notepad_view.content_stack.currentWidget(), self.notepad_view.editor_page)

        # Show settings
        self.notepad_view.show_settings()
        self.assertTrue(self.notepad_view.is_settings_open())
        self.assertEqual(self.notepad_view.content_stack.currentWidget(), self.settings)

        # Back requested restores editor
        self.settings.back_requested.emit()
        self.assertFalse(self.notepad_view.is_settings_open())
        self.assertEqual(self.notepad_view.content_stack.currentWidget(), self.notepad_view.editor_page)

        # Toolbar button triggers settings
        self.notepad_view.toolbar.btn_settings.click()
        self.assertTrue(self.notepad_view.is_settings_open())
        self.notepad_view.show_editor()
        self.assertFalse(self.notepad_view.is_settings_open())

    def test_theme_override_and_preferences(self):
        """Theme override and editor preferences update correctly."""
        emitted_modes = []
        self.settings.theme_override_changed.connect(emitted_modes.append)

        self.settings.theme_switcher.set_current("light")
        self.assertIn("light", emitted_modes)
        self.assertEqual(self.settings.get_theme_override(), "light")

        self.settings.wrap_switcher.set_current("off")
        self.assertFalse(self.settings._settings.get("editor.word_wrap"))

        self.settings.size_switcher.set_current("14")
        self.assertEqual(self.settings._settings.get("editor.font_size"), 14)


class TestClockSettingsView(unittest.TestCase):
    """Tests the inline ClockSettingsView and ClockMainView integration."""

    def setUp(self):
        self.clock_view = ClockMainView()
        self.clock_view.set_tab(TAB_CLOCK)
        self.settings = self.clock_view.view_settings

    def tearDown(self):
        self.settings._settings.set("appearance.theme_override", "system")
        self.clock_view.deleteLater()

    def test_settings_components_exist(self):
        """Verifies cards, back button, theme switcher, and about section exist."""
        self.assertIsInstance(self.settings.card_theme, VitreCard)
        self.assertIsInstance(self.settings.card_clock, VitreCard)
        self.assertIsInstance(self.settings.card_about, VitreCard)
        self.assertIsInstance(self.settings.theme_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.format_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.mode_switcher, VitreSegmentedControl)
        self.assertEqual(self.settings.btn_back.text(), "Geri")

    def test_inline_view_swapping(self):
        """ClockMainView flips between clock tabs and settings view."""
        self.assertFalse(self.clock_view.is_settings_open())
        self.assertEqual(self.clock_view.current_tab(), TAB_CLOCK)

        # Show settings
        self.clock_view.show_settings()
        self.assertTrue(self.clock_view.is_settings_open())
        self.assertEqual(self.clock_view.pages_stack.currentWidget(), self.settings)

        # Back button returns to current tab
        self.settings.back_requested.emit()
        self.assertFalse(self.clock_view.is_settings_open())
        self.assertEqual(self.clock_view.current_tab(), TAB_CLOCK)

        # Gear button in nav_bar toggles settings
        self.clock_view.btn_settings.click()
        self.assertTrue(self.clock_view.is_settings_open())
        self.clock_view.btn_settings.click()
        self.assertFalse(self.clock_view.is_settings_open())

    def test_clock_options_persistence(self):
        """Clock time format and view options update correctly."""
        self.settings.format_switcher.set_current("12h")
        self.assertEqual(self.settings._settings.get("time_format"), "12h")

        self.settings.mode_switcher.set_current("analog")
        self.assertEqual(self.settings._settings.get("clock_view_mode"), "analog")


class TestAppLayoutsArchitecture(unittest.TestCase):
    """Verifies that layouts/ across applications is properly structured and re-exported."""

    def test_notepad_layouts_exports(self):
        import src.vitre_notepad.layouts as lay
        self.assertTrue(hasattr(lay, "NotepadToolbar"))
        self.assertTrue(hasattr(lay, "NotepadTabBar"))
        self.assertTrue(hasattr(lay, "FindReplaceBar"))
        self.assertTrue(hasattr(lay, "NotepadStatusBar"))
        self.assertTrue(hasattr(lay, "DocumentPage"))
        self.assertTrue(hasattr(lay, "NotepadEditor"))

    def test_calculator_layouts_exports(self):
        import src.vitre_calculator.layouts as lay
        self.assertTrue(hasattr(lay, "CalculatorDisplayWidget"))
        self.assertTrue(hasattr(lay, "CalculatorKeypad"))
        self.assertTrue(hasattr(lay, "CalculatorHistoryPanel"))

    def test_clock_layouts_exports(self):
        import src.vitre_clock.layouts as lay
        self.assertTrue(hasattr(lay, "AnalogClockWidget"))
        self.assertTrue(hasattr(lay, "DigitalClockWidget"))
        self.assertTrue(hasattr(lay, "AlarmCard"))

    def test_direct_layouts_architecture(self):
        """Verifies that all 3 apps export their components directly via layouts."""
        import src.vitre_notepad.layouts as nw
        self.assertTrue(hasattr(nw, "NotepadToolbar"))
        self.assertTrue(hasattr(nw, "NotepadEditor"))
        import src.vitre_calculator.layouts as cw
        self.assertTrue(hasattr(cw, "CalculatorKeypad"))
        self.assertTrue(hasattr(cw, "CalculatorDisplayWidget"))
        import src.vitre_clock.layouts as clkw
        self.assertTrue(hasattr(clkw, "AnalogClockWidget"))
        self.assertTrue(hasattr(clkw, "DigitalClockWidget"))


if __name__ == "__main__":
    unittest.main()
