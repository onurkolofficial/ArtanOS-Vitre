# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Clock and Calendar controls:
- VitreClockWidget (Desktop Panel Clock & Date Control)
- VitreCalendarFlyout (Desktop Calendar & Agenda Surface)
- Legacy compatibility aliases and subclasses in vitre_shell
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QDate, QDateTime

from src.vitre_ui import (
    theme,
    VitreClockWidget,
    ClockWidget as VitreClockAlias,
    VitreCalendarFlyout,
    CalendarFlyout as VitreCalendarAlias,
    VIEW_DAYS,
    VIEW_MONTHS,
    VIEW_YEARS,
)
from src.vitre_shell.components.panels.widgets import ClockWidget as ShellClockWidget
from src.vitre_shell.components.calendar import CalendarFlyout as ShellCalendarFlyout


class TestVitreClockAndCalendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not QApplication.instance():
            cls.app = QApplication(sys.argv)
        else:
            cls.app = QApplication.instance()

    def test_vitre_clock_widget_basic(self):
        """Test panel clock initialization, text format, and active state."""
        clock = VitreClockWidget(theme=theme)
        self.assertTrue(clock.isCheckable())
        self.assertFalse(clock.is_open)
        self.assertFalse(clock.active)

        # Text should have been populated by _tick() and contain the ' · ' separator
        txt = clock.text()
        self.assertIn("·", txt)
        parts = txt.split("·")
        self.assertEqual(len(parts), 2)
        time_part, date_part = parts[0].strip(), parts[1].strip()
        self.assertTrue(len(time_part) >= 4)  # e.g. "22:15"
        self.assertTrue(len(date_part) >= 8)  # e.g. "20.10.2026"

        # Toggle open/active state
        clock.set_open(True)
        self.assertTrue(clock.is_open)
        self.assertTrue(clock.active)
        self.assertTrue(clock.isChecked())

        clock.set_active(False)
        self.assertFalse(clock.is_open)
        self.assertFalse(clock.active)
        self.assertFalse(clock.isChecked())

    def test_vitre_clock_widget_theme_switch(self):
        """Test clock widget theme updates in light and dark mode."""
        clock = VitreClockWidget(theme=theme)
        
        # Switch to light mode simulation
        class MockLightTheme:
            mode = "light"
            text = "#0f172a"
            border = "rgba(0, 0, 0, 0.1)"
            accent = "#0284c7"
            config = {"panel.showSeconds": True, "panel.clockFormat": "12h", "panel.dateFormat": "dd.MM.yyyy"}

        clock.update_theme(MockLightTheme())
        self.assertIn("color: #0f172a", clock.styleSheet())

        # Switch to dark mode simulation
        class MockDarkTheme:
            mode = "dark"
            text = "#f8fafc"
            border = "rgba(255, 255, 255, 0.1)"
            accent = "#38bdf8"
            config = {"panel.showSeconds": False, "panel.clockFormat": "24h", "panel.dateFormat": "dd.MM.yyyy"}

        clock.update_theme(MockDarkTheme())
        self.assertIn("color: #f8fafc", clock.styleSheet())

    def test_clock_widget_legacy_compatibility(self):
        """Test backwards compatibility for ClockWidget aliases and subclasses."""
        self.assertIs(VitreClockAlias, VitreClockWidget)
        legacy_clock = ShellClockWidget(theme=theme)
        self.assertIsInstance(legacy_clock, VitreClockWidget)
        self.assertTrue(hasattr(legacy_clock, "is_open"))
        self.assertTrue(hasattr(legacy_clock, "set_open"))

    def test_vitre_calendar_flyout_structure(self):
        """Test calendar flyout initialization, view modes, and navigation."""
        cal = VitreCalendarFlyout(theme=theme)
        self.assertEqual(cal.width(), 320)
        self.assertEqual(cal.height(), 336)
        self.assertEqual(cal.view_mode, VIEW_DAYS)
        self.assertEqual(cal.stack.count(), 3)
        self.assertEqual(cal.stack.currentIndex(), VIEW_DAYS)

        # Header button shows current month and year
        cur_year = cal.current_date.year()
        self.assertIn(str(cur_year), cal.btn_header.text())

        # Navigate through view levels: DAYS -> MONTHS -> YEARS -> MONTHS
        cal._on_header_clicked()
        self.assertEqual(cal.view_mode, VIEW_MONTHS)
        self.assertEqual(cal.stack.currentIndex(), VIEW_MONTHS)
        self.assertEqual(cal.btn_header.text(), str(cur_year))

        cal._on_header_clicked()
        self.assertEqual(cal.view_mode, VIEW_YEARS)
        self.assertEqual(cal.stack.currentIndex(), VIEW_YEARS)
        self.assertIn("-", cal.btn_header.text())  # Range format e.g. "2016 - 2027"

        cal._on_header_clicked()
        self.assertEqual(cal.view_mode, VIEW_MONTHS)
        self.assertEqual(cal.stack.currentIndex(), VIEW_MONTHS)

        # Return to DAYS by selecting a month
        cal._select_month(5)
        self.assertEqual(cal.view_mode, VIEW_DAYS)
        self.assertEqual(cal.stack.currentIndex(), VIEW_DAYS)
        self.assertEqual(cal.view_date.month(), 5)

    def test_vitre_calendar_flyout_prev_next_and_today(self):
        """Test prev/next month navigation and jumping back to Today."""
        cal = VitreCalendarFlyout(theme=theme)
        orig_month = cal.view_date.month()
        orig_year = cal.view_date.year()

        # Prev month
        cal._on_prev_clicked()
        expected_prev_month = 12 if orig_month == 1 else orig_month - 1
        self.assertEqual(cal.view_date.month(), expected_prev_month)

        # Next month twice
        cal._on_next_clicked()
        cal._on_next_clicked()
        expected_next_month = 1 if orig_month == 12 else orig_month + 1
        self.assertEqual(cal.view_date.month(), expected_next_month)

        # Jump back to Today
        signal_received = []
        cal.date_selected.connect(lambda d: signal_received.append(d))
        cal._go_today()

        self.assertEqual(cal.view_date.year(), cal.current_date.year())
        self.assertEqual(cal.view_date.month(), cal.current_date.month())
        self.assertEqual(cal.selected_date, cal.current_date)
        self.assertEqual(len(signal_received), 1)
        self.assertEqual(signal_received[0], cal.current_date)

    def test_vitre_calendar_date_selection(self):
        """Test day selection signal emission."""
        cal = VitreCalendarFlyout(theme=theme)
        selected = []
        cal.date_selected.connect(lambda d: selected.append(d))

        target = QDate(2026, 10, 25)
        cal._select_day(target)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0], target)
        self.assertEqual(cal.selected_date, target)

    def test_vitre_calendar_theme_and_styles(self):
        """Test calendar styling updates during theme switches."""
        cal = VitreCalendarFlyout(theme=theme)

        class MockLightTheme:
            mode = "light"
            text = "#0f172a"
            text_secondary = "#475569"
            text_muted = "#64748b"
            border = "rgba(0, 0, 0, 0.1)"
            accent = "#0284c7"

        cal.update_theme(MockLightTheme())
        header_style = cal.btn_header.styleSheet()
        self.assertIn("color: #0f172a", header_style)
        stack_style = cal.stack.styleSheet()
        self.assertIn("color: #0f172a", stack_style)
        self.assertIn("background: #0284c7", stack_style)

        class MockDarkTheme:
            mode = "dark"
            text = "#f8fafc"
            text_secondary = "#94a3b8"
            text_muted = "#64748b"
            border = "rgba(255, 255, 255, 0.1)"
            accent = "#38bdf8"

        cal.update_theme(MockDarkTheme())
        header_style_dark = cal.btn_header.styleSheet()
        self.assertIn("color: #f8fafc", header_style_dark)
        stack_style_dark = cal.stack.styleSheet()
        self.assertIn("color: #f8fafc", stack_style_dark)
        self.assertIn("background: #38bdf8", stack_style_dark)

    def test_calendar_flyout_legacy_compatibility(self):
        """Test backwards compatibility for CalendarFlyout aliases and subclasses."""
        self.assertIs(VitreCalendarAlias, VitreCalendarFlyout)
        legacy_cal = ShellCalendarFlyout(theme=theme)
        self.assertIsInstance(legacy_cal, VitreCalendarFlyout)
        self.assertTrue(hasattr(legacy_cal, "date_selected"))
        self.assertTrue(hasattr(legacy_cal, "animate_show"))
        self.assertTrue(hasattr(legacy_cal, "animate_hide"))


if __name__ == "__main__":
    unittest.main()
