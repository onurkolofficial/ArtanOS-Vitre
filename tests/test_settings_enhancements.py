# -*- coding: utf-8 -*-
"""
Tests for Vitre Apps Settings Enhancements:
1. Fullscreen Settings View Takeover (hiding tabs/toolbars/navbars when settings opens)
2. Redesigned Settings Gear Icon (crisp vector Fluent/Lucide icon)
3. Frosted Rounded Scrollbar styling matching Vitre UI
4. Functional wiring of app-specific preferences across Notepad, Clock, and Calculator
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

# Ensure QApplication instance exists
app = QApplication.instance()
if not app:
    app = QApplication(sys.argv)

from src.vitre_ui import SvgIconHelper
from src.vitre_notepad.views.main_view import NotepadMainView
from src.vitre_clock.views.main_view import ClockMainView
from src.vitre_clock.controllers.clock_controller import ClockController
from src.vitre_calculator.views.main_view import CalculatorMainView
from src.vitre_calculator.controllers.calc_controller import CalculatorController
from src.vitre_calculator.core.constants import CalcMode, AngleMode


class TestSettingsGearIcon(unittest.TestCase):
    """Verifies the redesigned vector settings gear icon."""

    def test_gear_icon_rendering(self):
        pm = SvgIconHelper.pixmap("settings", "#38bdf8", 24)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 24)
        self.assertEqual(pm.height(), 24)

    def test_gear_icon_themes(self):
        for theme_name in ("vitre-default", "vitre-glass", "vitre-pastel", "system:Adwaita"):
            SvgIconHelper.set_theme(theme_name)
            pm = SvgIconHelper.pixmap("settings", "#ffffff", 16)
            self.assertFalse(pm.isNull(), f"Settings icon failed to render in theme {theme_name}")
        # Reset theme back to default
        SvgIconHelper.set_theme("vitre-default")


class TestNotepadSettingsEnhancements(unittest.TestCase):
    """Verifies Notepad full-screen settings, scrollbar styling, and functional preferences."""

    def setUp(self):
        self.view = NotepadMainView()
        self.view.show()
        # Add an initial document tab
        self.page = self.view.new_tab()

    def tearDown(self):
        self.view.close()

    def test_fullscreen_settings_takeover(self):
        # By default, editor page is active and toolbar is visible
        self.assertFalse(self.view.is_settings_open())
        self.assertFalse(self.view.toolbar.isHidden())

        # Show settings: toolbar and tabbar should be hidden to yield full client area
        self.view.show_settings()
        self.assertTrue(self.view.is_settings_open())
        self.assertTrue(self.view.toolbar.isHidden())
        self.assertTrue(self.view.tab_bar.isHidden())

        # Return to editor: toolbar and tabbar must be restored
        self.view.show_editor()
        self.assertFalse(self.view.is_settings_open())
        self.assertFalse(self.view.toolbar.isHidden())
        self.assertFalse(self.view.tab_bar.isHidden())

    def test_scrollbar_styling(self):
        vbar = self.view.settings_view.scroll_area.verticalScrollBar()
        self.assertIsNotNone(vbar)
        self.assertIn("QScrollBar:vertical", vbar.styleSheet())

    def test_word_wrap_preference_wiring(self):
        # Change word wrap to off in settings
        self.view.settings_view.wrap_switcher.set_current("off")
        self.assertFalse(self.page.editor.word_wrap)
        self.assertFalse(self.view.toolbar.btn_wrap.isChecked())

        # Change word wrap to on in settings
        self.view.settings_view.wrap_switcher.set_current("on")
        self.assertTrue(self.page.editor.word_wrap)
        self.assertTrue(self.view.toolbar.btn_wrap.isChecked())

    def test_font_size_preference_wiring(self):
        # Change font size to 16pt in settings
        self.view.settings_view.size_switcher.set_current("16")
        self.assertEqual(self.page.editor.font_size, 16)
        self.assertEqual(self.view.toolbar.combo_size.currentText(), "16")

        # Change font size to 11pt in settings
        self.view.settings_view.size_switcher.set_current("11")
        self.assertEqual(self.page.editor.font_size, 11)
        self.assertEqual(self.view.toolbar.combo_size.currentText(), "11")


class TestClockSettingsEnhancements(unittest.TestCase):
    """Verifies Clock full-screen settings, scrollbar styling, and functional preferences."""

    def setUp(self):
        self.controller = ClockController()
        self.view = ClockMainView(controller=self.controller)
        self.view.show()

    def tearDown(self):
        self.view.close()

    def test_fullscreen_settings_takeover(self):
        # Initially on clock page, nav_bar is visible
        self.assertFalse(self.view.is_settings_open())
        self.assertFalse(self.view.nav_bar.isHidden())

        # Open settings: nav_bar must be hidden so settings takes over entire client area
        self.view.show_settings()
        self.assertTrue(self.view.is_settings_open())
        self.assertTrue(self.view.nav_bar.isHidden())

        # Exit settings: nav_bar is restored
        self.view.hide_settings()
        self.assertFalse(self.view.is_settings_open())
        self.assertFalse(self.view.nav_bar.isHidden())

    def test_scrollbar_styling(self):
        vbar = self.view.view_settings.scroll_area.verticalScrollBar()
        self.assertIsNotNone(vbar)
        self.assertIn("QScrollBar:vertical", vbar.styleSheet())

    def test_time_format_preference_wiring(self):
        # Switch to 12h format
        self.view.view_settings.format_switcher.set_current("12h")
        dc_text = self.view.view_clock.digital_clock.lbl_time.text()
        self.assertTrue("AM" in dc_text or "PM" in dc_text, f"Expected AM/PM in '{dc_text}'")

        # Switch back to 24h format
        self.view.view_settings.format_switcher.set_current("24h")
        dc_text_24 = self.view.view_clock.digital_clock.lbl_time.text()
        self.assertNotIn("AM", dc_text_24)
        self.assertNotIn("PM", dc_text_24)

    def test_clock_view_mode_preference_wiring(self):
        # Mode: Analog only
        self.view.view_settings.mode_switcher.set_current("analog")
        self.assertFalse(self.view.view_clock.analog_clock.isHidden())
        self.assertTrue(self.view.view_clock.digital_clock.isHidden())

        # Mode: Digital only
        self.view.view_settings.mode_switcher.set_current("digital")
        self.assertTrue(self.view.view_clock.analog_clock.isHidden())
        self.assertFalse(self.view.view_clock.digital_clock.isHidden())

        # Mode: Both
        self.view.view_settings.mode_switcher.set_current("both")
        self.assertFalse(self.view.view_clock.analog_clock.isHidden())
        self.assertFalse(self.view.view_clock.digital_clock.isHidden())


class TestCalculatorSettingsEnhancements(unittest.TestCase):
    """Verifies Calculator full-screen settings, scrollbar styling, and functional preferences."""

    def setUp(self):
        self.controller = CalculatorController()
        self.view = CalculatorMainView(controller=self.controller)
        self.view.show()

    def tearDown(self):
        self.view.close()

    def test_fullscreen_settings_takeover(self):
        self.assertFalse(self.view.is_settings_open())
        self.assertEqual(self.view.view_stack.currentWidget(), self.view.calc_page)

        self.view.show_settings()
        self.assertTrue(self.view.is_settings_open())
        self.assertEqual(self.view.view_stack.currentWidget(), self.view.settings_view)

        self.view.show_calculator()
        self.assertFalse(self.view.is_settings_open())
        self.assertEqual(self.view.view_stack.currentWidget(), self.view.calc_page)

    def test_scrollbar_styling(self):
        vbar = self.view.settings_view.scroll_area.verticalScrollBar()
        self.assertIsNotNone(vbar)
        self.assertIn("QScrollBar:vertical", vbar.styleSheet())

    def test_calc_mode_preference_wiring(self):
        # Switch to scientific mode in settings
        self.view.settings_view.mode_switcher.set_current(CalcMode.ADVANCED)
        self.assertEqual(self.view.controller.mode, CalcMode.ADVANCED)
        self.assertEqual(self.view.mode_switcher.current(), CalcMode.ADVANCED)

        # Switch back to normal mode
        self.view.settings_view.mode_switcher.set_current(CalcMode.NORMAL)
        self.assertEqual(self.view.controller.mode, CalcMode.NORMAL)
        self.assertEqual(self.view.mode_switcher.current(), CalcMode.NORMAL)

    def test_angle_mode_preference_wiring(self):
        # Switch to RAD in settings
        self.view.settings_view.angle_switcher.set_current(AngleMode.RAD)
        self.assertEqual(self.view.engine.angle_mode, AngleMode.RAD)
        self.assertEqual(self.view.display.angle_btn.text(), "RAD")

        # Switch to DEG in settings
        self.view.settings_view.angle_switcher.set_current(AngleMode.DEG)
        self.assertEqual(self.view.engine.angle_mode, AngleMode.DEG)
        self.assertEqual(self.view.display.angle_btn.text(), "DEG")


if __name__ == "__main__":
    unittest.main()
