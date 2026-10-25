# -*- coding: utf-8 -*-
"""
Tests for Dark-to-Light and Light-to-Dark Theme Transitions across
Vitre UI Components, Vitre Clock, and Vitre Notepad.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from src.vitre_ui import (
    VitreTheme, VitrePalette, VitreMenu, VitreButton, VitreCheckbox,
    VitreInput, VitreSegmentedControl
)
from src.vitre_clock.views.stopwatch_view import StopwatchViewWidget
from src.vitre_clock.views.timer_view import TimerViewWidget
from src.vitre_clock.views.clock_view import ClockViewWidget
from src.vitre_clock.views.alarm_view import AlarmViewWidget
from src.vitre_clock.views.main_view import ClockMainView
from src.vitre_clock.controllers.clock_controller import ClockController
from src.vitre_clock.controllers.stopwatch_controller import StopwatchController
from src.vitre_clock.controllers.timer_controller import TimerController
from src.vitre_clock.controllers.alarm_controller import AlarmController

from src.vitre_notepad.layouts.toolbar import NotepadToolbar
from src.vitre_notepad.layouts.tab_bar import NotepadTabBar
from src.vitre_notepad.views.main_view import NotepadMainView


class TestThemeTransitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self):
        # Reset back to dark theme after each test
        VitreTheme.set_mode("dark")

    def test_vitre_menu_theme_transition(self):
        """Verifies VitreMenu dynamically changes icon and text colors on theme mode changes."""
        VitreTheme.set_mode("dark")
        menu = VitreMenu()
        self.assertIn(menu._get_theme_icon_color().lower(), ["#ffffff", "#f8fafc"])

        # Switch to light mode
        VitreTheme.set_mode("light")
        self.assertEqual(menu._get_theme_icon_color(), "#0f172a")

        # Switch back to dark mode
        VitreTheme.set_mode("dark")
        self.assertIn(menu._get_theme_icon_color().lower(), ["#ffffff", "#f8fafc"])

        menu.close()
        menu.deleteLater()

    def test_clock_stopwatch_laps_text_color_transition(self):
        """Verifies 'Turlar' / Laps label updates from white (#f8fafc) in dark mode to slate (#0f172a) in light mode."""
        VitreTheme.set_mode("dark")
        ctrl = StopwatchController()
        view = StopwatchViewWidget(controller=ctrl)

        # In dark mode, color should match text_primary (#f8fafc)
        pal_dark = VitreTheme.current()
        self.assertIn(pal_dark.text_primary, view.lbl_laps.styleSheet())

        # Switch to light mode
        VitreTheme.set_mode("light")
        pal_light = VitreTheme.current()
        self.assertIn(pal_light.text_primary, view.lbl_laps.styleSheet())
        self.assertEqual(pal_light.text_primary, "#0f172a")

        # Switch back to dark
        VitreTheme.set_mode("dark")
        self.assertIn(pal_dark.text_primary, view.lbl_laps.styleSheet())

        view.close()
        view.deleteLater()

    def test_clock_timer_labels_theme_transition(self):
        """Verifies TimerView presets, custom, and time labels update color on theme toggle."""
        VitreTheme.set_mode("dark")
        ctrl = TimerController()
        view = TimerViewWidget(controller=ctrl)

        pal_dark = VitreTheme.current()
        self.assertIn(pal_dark.text_primary, view.lbl_presets.styleSheet())
        self.assertIn(pal_dark.text_primary, view.lbl_custom.styleSheet())

        # Switch to light mode
        VitreTheme.set_mode("light")
        pal_light = VitreTheme.current()
        self.assertIn(pal_light.text_primary, view.lbl_presets.styleSheet())
        self.assertIn(pal_light.text_primary, view.lbl_custom.styleSheet())
        self.assertIn(pal_light.text_muted, view.lbl_h.styleSheet())

        view.close()
        view.deleteLater()

    def test_clock_world_and_alarm_views_theme_transition(self):
        """Verifies ClockView divider/header and AlarmView title/sub respond to theme mode."""
        VitreTheme.set_mode("dark")
        clock_ctrl = ClockController()
        clock_view = ClockViewWidget(controller=clock_ctrl)
        alarm_view = AlarmViewWidget(controller=clock_ctrl.alarm_controller)

        # Switch to light
        VitreTheme.set_mode("light")
        pal_light = VitreTheme.current()
        self.assertIn(pal_light.text_primary, clock_view.lbl_world.styleSheet())
        self.assertIn(pal_light.text_primary, alarm_view.lbl_title.styleSheet())
        self.assertIn(pal_light.text_muted, alarm_view.lbl_sub.styleSheet())

        clock_view.close()
        clock_view.deleteLater()
        alarm_view.close()
        alarm_view.deleteLater()

    def test_clock_main_view_cascade(self):
        """Verifies ClockMainView cascades theme updates to all embedded tabs."""
        VitreTheme.set_mode("dark")
        main_view = ClockMainView()

        # Switch to light mode
        VitreTheme.set_mode("light")
        pal_light = VitreTheme.current()
        self.assertIn(pal_light.text_primary, main_view.view_stopwatch.lbl_laps.styleSheet())
        self.assertIn(pal_light.text_primary, main_view.view_timer.lbl_presets.styleSheet())
        self.assertIn(pal_light.text_primary, main_view.view_clock.lbl_world.styleSheet())
        self.assertIn(pal_light.text_primary, main_view.view_alarm.lbl_title.styleSheet())

        main_view.close()
        main_view.deleteLater()

    def test_notepad_toolbar_theme_transition(self):
        """Verifies NotepadToolbar format button icons and menu buttons update on theme change."""
        VitreTheme.set_mode("dark")
        tb = NotepadToolbar()
        self.assertTrue(tb.is_dark)
        self.assertIn("#f8fafc", tb.styleSheet())

        # Switch to light mode
        VitreTheme.set_mode("light")
        self.assertFalse(tb.is_dark)
        self.assertIn("#0f172a", tb.styleSheet())

        # Verify format buttons registry is populated and functional
        self.assertGreater(len(tb._format_buttons), 10)
        for btn, _ in tb._format_buttons:
            self.assertFalse(btn.icon().isNull())

        # Switch back to dark mode
        VitreTheme.set_mode("dark")
        self.assertTrue(tb.is_dark)
        self.assertIn("#f8fafc", tb.styleSheet())

        tb.close()
        tb.deleteLater()

    def test_notepad_tab_bar_theme_transition(self):
        """Verifies NotepadTabBar tabs and '+' new tab button update colors on theme change."""
        VitreTheme.set_mode("dark")
        tab_bar = NotepadTabBar()
        t1 = tab_bar.add_tab("tab-1", "Adsız.txt")
        self.assertTrue(tab_bar.is_dark)

        # Switch to light mode
        VitreTheme.set_mode("light")
        self.assertFalse(tab_bar.is_dark)
        tab_item = tab_bar._tabs[0]
        self.assertFalse(tab_item.is_dark)
        self.assertIn("#0f172a", tab_item.styleSheet())

        # Switch back to dark
        VitreTheme.set_mode("dark")
        self.assertTrue(tab_bar.is_dark)
        self.assertTrue(tab_item.is_dark)
        self.assertIn("#ffffff", tab_item.styleSheet())

        tab_bar.close()
        tab_bar.deleteLater()

    def test_notepad_main_view_cascade(self):
        """Verifies NotepadMainView cascades theme updates to toolbar, tabbar, and statusbar."""
        VitreTheme.set_mode("dark")
        main_view = NotepadMainView()
        main_view.settings_view.theme_switcher.set_current("system")
        self.assertTrue(main_view._is_dark)

        # Switch to light mode
        VitreTheme.set_mode("light")
        self.assertFalse(main_view._is_dark)
        self.assertFalse(main_view.toolbar.is_dark)
        self.assertFalse(main_view.tab_bar.is_dark)
        self.assertFalse(main_view.status_bar.is_dark)

        main_view.close()
        main_view.deleteLater()

    def test_vitre_ui_controls_theme_responsiveness(self):
        """Verifies standard Vitre UI controls (Button, Checkbox, Input) respond to live theme toggling."""
        VitreTheme.set_mode("dark")
        btn = VitreButton("Action", variant="secondary")
        chk = VitreCheckbox("Check me")
        inp = VitreInput()

        self.assertEqual(btn._get_text_color().name().lower(), "#f8fafc")

        # Switch to light mode
        VitreTheme.set_mode("light")
        self.assertEqual(btn._get_text_color().name().lower(), "#0f172a")

        # Switch back to dark mode
        VitreTheme.set_mode("dark")
        self.assertEqual(btn._get_text_color().name().lower(), "#f8fafc")

        btn.close()
        chk.close()
        inp.close()


if __name__ == "__main__":
    unittest.main()
