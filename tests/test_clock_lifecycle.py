# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Clock Lifecycle & Application Architecture Verification.
Verifies that:
- VitreClockApp inherits from VitreApplication cleanly
- CLI argument parsing for custom --tab (clock, alarm, stopwatch, timer) works
- State saving/restoration preserves active tab, clock display mode, and timer settings
- Standalone VitreClockWindow scaffold integrates with the application
- IPC single-instance tab switching behaves correctly
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_clock.app import VitreClockApp
from src.vitre_clock.window import VitreClockWindow
from src.vitre_clock.core.constants import (
    TAB_CLOCK, TAB_ALARM, TAB_STOPWATCH, TAB_TIMER,
    MODE_BOTH, MODE_DIGITAL
)


class TestVitreClockApp(unittest.TestCase):
    """Verifies the architecture and lifecycle integration of VitreClockApp."""

    def test_clock_app_instantiation(self):
        clock_app = VitreClockApp()
        self.assertEqual(clock_app.app_id, "vitre-clock")
        self.assertFalse(clock_app.single_instance_enabled)
        self.assertEqual(clock_app.version, "1.0.0.202611")

    def test_cli_tab_parsing(self):
        clock_app = VitreClockApp()
        args_alarm = clock_app.parse_arguments(["vitre-clock", "--tab", "alarm"])
        self.assertEqual(args_alarm.tab, "alarm")

        args_sw = clock_app.parse_arguments(["vitre-clock", "--tab", "stopwatch"])
        self.assertEqual(args_sw.tab, "stopwatch")

        args_tm = clock_app.parse_arguments(["vitre-clock", "--tab", "timer"])
        self.assertEqual(args_tm.tab, "timer")

        args_clk = clock_app.parse_arguments(["vitre-clock", "--tab", "clock"])
        self.assertEqual(args_clk.tab, "clock")

    def test_state_persistence(self):
        clock_app = VitreClockApp()
        clock_app.settings.reset_to_defaults(auto_save=False)

        win = clock_app.create_main_window()
        self.assertIsInstance(win, VitreClockWindow)
        clock_app.set_main_window(win)

        # Switch to Stopwatch tab and Digital display mode
        win.content_widget.set_tab(TAB_STOPWATCH)
        win.controller.set_display_mode(MODE_DIGITAL)
        win.controller.timer_controller.total_seconds = 600

        state = {}
        clock_app.on_save_state(state)
        self.assertEqual(state.get("active_tab"), TAB_STOPWATCH)
        self.assertEqual(state.get("clock_display_mode"), MODE_DIGITAL)
        self.assertEqual(state.get("last_timer_seconds"), 600)

        # Restore in fresh window
        win2 = clock_app.create_main_window()
        clock_app.set_main_window(win2)
        clock_app.on_restore_state(state)
        self.assertEqual(win2.content_widget.current_tab(), TAB_STOPWATCH)
        self.assertEqual(win2.controller.display_mode, MODE_DIGITAL)

        win.close()
        win2.close()

    def test_new_instance_tab_switch(self):
        clock_app = VitreClockApp()
        win = clock_app.create_main_window()
        clock_app.set_main_window(win)

        win.content_widget.set_tab(TAB_CLOCK)
        self.assertEqual(win.content_widget.current_tab(), TAB_CLOCK)

        # Simulate second instance sending "--tab", "alarm"
        clock_app.on_new_instance(["--tab", "alarm"], str(PROJECT_ROOT))
        self.assertEqual(win.content_widget.current_tab(), TAB_ALARM)

        # Simulate second instance sending "--tab=timer"
        clock_app.on_new_instance(["--tab=timer"], str(PROJECT_ROOT))
        self.assertEqual(win.content_widget.current_tab(), TAB_TIMER)

        win.close()

    def test_alarm_edit_dialog_render(self):
        """Verifies AlarmEditDialog and VitreCheckbox render and move without paintEvent errors."""
        from src.vitre_clock.layouts.dialogs.alarm_edit_dialog import AlarmEditDialog
        from src.vitre_clock.data.models.alarm_item import AlarmItem
        from PySide6.QtGui import QPixmap

        dialog = AlarmEditDialog(AlarmItem(time_str="08:30", label="Test Alarm", sound=True))
        dialog.resize(360, 420)
        pm = QPixmap(360, 420)
        dialog.render(pm)
        dialog.move(60, 60)
        dialog.render(pm)
        self.assertTrue(dialog.chk_sound.isChecked())
        dialog.close()


if __name__ == "__main__":
    unittest.main()
