# -*- coding: utf-8 -*-
"""
Unit tests for Vitre Clock (vitre-clock).
Covers models, widgets (face, clock view, alarm view, stopwatch, timer),
standalone window, storage, and shell integration.
"""

import sys
import unittest
import tempfile
import json
from pathlib import Path
from datetime import datetime

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSize

from src.vitre_clock.models import (
    AlarmItem, WorldCity, LapRecord, ClockStorage, POPULAR_CITIES
)
from src.vitre_clock.widgets.clock_face import AnalogClockWidget, DigitalClockWidget
from src.vitre_clock.widgets.clock_view import ClockViewWidget, WorldCityCard, AddCityDialog
from src.vitre_clock.widgets.alarm_view import AlarmViewWidget, AlarmCard, AlarmEditDialog
from src.vitre_clock.widgets.stopwatch_view import StopwatchViewWidget, StopwatchRingWidget
from src.vitre_clock.widgets.timer_view import TimerViewWidget, TimerRingWidget
from src.vitre_clock.window import (
    ClockContentWidget, VitreClockWindow, create_clock_widget
)
from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper

app = QApplication.instance() or QApplication(sys.argv)


class TestClockModels(unittest.TestCase):
    """Test data models and storage serialization."""

    def test_world_city(self):
        city = WorldCity("tokyo", "Tokyo", "Japan", 9.0, "🗼")
        d = city.to_dict()
        self.assertEqual(d["id"], "tokyo")
        self.assertEqual(d["name"], "Tokyo")
        self.assertEqual(d["country"], "Japan")
        self.assertEqual(d["offset_hours"], 9.0)

        recon = WorldCity.from_dict(d)
        self.assertEqual(recon.id, "tokyo")
        self.assertEqual(recon.name, "Tokyo")
        self.assertEqual(recon.offset_hours, 9.0)

        # Test diff string calculation
        diff_str = recon.get_diff_str()
        self.assertTrue(len(diff_str) > 0)

    def test_alarm_item(self):
        alarm = AlarmItem(
            alarm_id="test-1",
            time_str="07:30",
            label="Morning Alarm",
            enabled=True,
            repeat_days=[0, 1, 2, 3, 4],  # Weekdays
            sound=True
        )
        self.assertEqual(alarm.time_str, "07:30")
        self.assertEqual(alarm.hour, 7)
        self.assertEqual(alarm.minute, 30)

        d = alarm.to_dict()
        self.assertEqual(d["id"], "test-1")
        self.assertEqual(d["time_str"], "07:30")

        recon = AlarmItem.from_dict(d)
        self.assertEqual(recon.label, "Morning Alarm")
        self.assertEqual(recon.repeat_days, [0, 1, 2, 3, 4])

        # Test trigger logic
        now_match = datetime(2026, 10, 12, 7, 30, 15)  # Oct 12 2026 is Monday (day 0)
        self.assertTrue(alarm.should_fire(now_match))

        now_wrong_min = datetime(2026, 10, 12, 7, 31, 0)
        self.assertFalse(alarm.should_fire(now_wrong_min))

        now_weekend = datetime(2026, 10, 11, 7, 30, 0)  # Sunday (day 6)
        self.assertFalse(alarm.should_fire(now_weekend))

        # Test snoozing
        alarm.snooze(10)
        self.assertTrue(alarm.snooze_until > 0)

        # Test mark fired
        alarm.mark_fired(now_match)
        self.assertEqual(alarm.last_fired_date, "2026-10-12")

    def test_lap_record(self):
        lap = LapRecord(lap_num=1, lap_ms=65430, total_ms=125430)
        self.assertEqual(lap.lap_num, 1)
        self.assertEqual(lap.lap_ms, 65430)
        self.assertEqual(LapRecord.format_ms(500), "00:00.50")
        self.assertEqual(LapRecord.format_ms(65430), "01:05.43")
        self.assertEqual(LapRecord.format_ms(3661020), "01:01:01.02")

    def test_storage(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            temp_path = Path(tf.name)

        old_config = ClockStorage.CONFIG_FILE
        try:
            ClockStorage.CONFIG_FILE = temp_path
            data = ClockStorage.load()
            self.assertIn("alarms", data)
            self.assertIn("world_cities", data)

            data["test_key"] = "vitre_test_value"
            saved = ClockStorage.save(data)
            self.assertTrue(saved)

            reloaded = ClockStorage.load()
            self.assertEqual(reloaded.get("test_key"), "vitre_test_value")
        finally:
            ClockStorage.CONFIG_FILE = old_config
            if temp_path.exists():
                temp_path.unlink()


class TestClockWidgets(unittest.TestCase):
    """Test visual clock face, stopwatch and timer widgets."""

    def test_analog_clock_widget(self):
        analog = AnalogClockWidget()
        self.assertIsNotNone(analog)
        analog.resize(200, 200)
        analog.update()

    def test_digital_clock_widget(self):
        digital = DigitalClockWidget()
        self.assertIsNotNone(digital)
        digital._refresh_time()

    def test_clock_view_modes(self):
        view = ClockViewWidget()
        self.assertIsNotNone(view)

        # Mode switching
        view._set_display_mode("analog")
        self.assertEqual(view.display_mode, "analog")
        self.assertFalse(view.analog_clock.isHidden())
        self.assertTrue(view.digital_clock.isHidden())

        view._set_display_mode("digital")
        self.assertEqual(view.display_mode, "digital")
        self.assertTrue(view.analog_clock.isHidden())
        self.assertFalse(view.digital_clock.isHidden())

        view._set_display_mode("both")
        self.assertEqual(view.display_mode, "both")
        self.assertFalse(view.analog_clock.isHidden())
        self.assertFalse(view.digital_clock.isHidden())

    def test_stopwatch_controls(self):
        sw = StopwatchViewWidget()
        self.assertIsNotNone(sw)
        self.assertFalse(sw.is_running)

        # Start
        sw._toggle_start()
        self.assertTrue(sw.is_running)

        # Lap
        sw._on_lap()
        self.assertEqual(len(sw.laps), 1)

        # Pause
        sw._toggle_start()
        self.assertFalse(sw.is_running)

        # Reset
        sw._on_reset()
        self.assertEqual(sw.accumulated_ms, 0)
        self.assertEqual(len(sw.laps), 1)

        # Clear laps
        sw._on_clear_laps()
        self.assertEqual(len(sw.laps), 0)

    def test_timer_controls(self):
        tv = TimerViewWidget()
        self.assertIsNotNone(tv)
        self.assertFalse(tv.is_running)

        # Set duration to 180 seconds (3 mins)
        tv._set_timer_duration(180)
        self.assertEqual(tv.total_seconds, 180)
        self.assertEqual(tv.remaining_seconds, 180)

        # Start
        tv._toggle_start()
        self.assertTrue(tv.is_running)

        # Pause
        tv._toggle_start()
        self.assertFalse(tv.is_running)

        # Reset
        tv._on_reset()
        self.assertEqual(tv.remaining_seconds, 180)

    def test_alarm_view_ui(self):
        av = AlarmViewWidget()
        self.assertIsNotNone(av)
        self.assertTrue(len(av.alarms) >= 0)

        # Test toggling first alarm if exists
        if av.alarms:
            first_alarm = av.alarms[0]
            orig_state = first_alarm.enabled
            av._on_alarm_toggled(first_alarm, not orig_state)
            self.assertEqual(first_alarm.enabled, not orig_state)
            # Revert
            av._on_alarm_toggled(first_alarm, orig_state)

    def test_alarm_toggle_switch_widget(self):
        from src.vitre_clock.widgets.alarm_view import AlarmToggleSwitch
        sw = AlarmToggleSwitch(checked=False)
        self.assertFalse(sw.isChecked())
        self.assertEqual(sw.thumb_position, 0.0)

        sw.setChecked(True, animate=False)
        self.assertTrue(sw.isChecked())
        self.assertEqual(sw.thumb_position, 1.0)

        sw.toggle()
        self.assertFalse(sw.isChecked())

    def test_add_city_system_dialog(self):
        from src.vitre_shell.qvitre.dialog import QVitreDialog
        dlg = AddCityDialog(existing_ids=["istanbul"])
        self.assertIsInstance(dlg, QVitreDialog)
        self.assertIsNotNone(dlg.titlebar)
        self.assertEqual(dlg.list_widget.count() > 0, True)

        # Test filter
        dlg._filter_cities("tokyo")
        self.assertEqual(dlg.list_widget.count(), 1)
        dlg._filter_cities("")
        self.assertTrue(dlg.list_widget.count() > 5)

    def test_alarm_edit_system_dialog(self):
        from src.vitre_shell.qvitre.dialog import QVitreDialog
        from src.vitre_clock.widgets.alarm_view import AlarmEditDialog
        dlg = AlarmEditDialog()
        self.assertIsInstance(dlg, QVitreDialog)
        self.assertIsNotNone(dlg.titlebar)
        self.assertEqual(dlg.spin_hour.textFromValue(7), "07")
        self.assertEqual(dlg.spin_min.textFromValue(5), "05")

        # Test editing values
        dlg.spin_hour.setValue(8)
        dlg.spin_min.setValue(45)
        dlg.txt_label.setText("Toplantı")
        dlg.chk_sound.setChecked(True)
        dlg._on_save()

        self.assertEqual(dlg.alarm.time_str, "08:45")
        self.assertEqual(dlg.alarm.label, "Toplantı")
        self.assertTrue(dlg.alarm.sound)
        self.assertTrue(dlg.alarm.enabled)

    def test_status_pill_alarm_integration(self):
        from src.vitre_shell.components.panel import StatusPill
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.event_bus import bus
        theme = Theme(config)
        pill = StatusPill(theme=theme, bridge=None)

        self.assertIsNotNone(pill.alarm_icon)
        # Verify alarm_icon is at index 0 (far left of StatusPill layout)
        layout = pill.layout()
        self.assertEqual(layout.indexOf(pill.alarm_icon), 0)

        # Explicit visible True
        pill._set_alarm_visible(True)
        self.assertFalse(pill.alarm_icon.isHidden())

        # Explicit visible False
        pill._set_alarm_visible(False)
        self.assertTrue(pill.alarm_icon.isHidden())

        # Event bus emit True
        bus.emit("alarm_state_changed", True)
        self.assertFalse(pill.alarm_icon.isHidden())

        # Event bus emit False
        bus.emit("alarm_state_changed", False)
        self.assertTrue(pill.alarm_icon.isHidden())


class TestClockWindowAndIntegration(unittest.TestCase):
    """Test full ClockContentWidget, standalone window, and Shell integration."""

    def test_clock_content_widget_tabs(self):
        cw = ClockContentWidget()
        self.assertIsNotNone(cw)

        # Test tab switching
        cw.set_tab("alarm")
        self.assertEqual(cw.pages_stack.currentIndex(), 1)

        cw.set_tab("stopwatch")
        self.assertEqual(cw.pages_stack.currentIndex(), 2)

        cw.set_tab("timer")
        self.assertEqual(cw.pages_stack.currentIndex(), 3)

        cw.set_tab("clock")
        self.assertEqual(cw.pages_stack.currentIndex(), 0)

        # Test retranslate_ui doesn't raise
        cw.retranslate_ui()

    def test_create_clock_widget_factory(self):
        widget = create_clock_widget()
        self.assertIsInstance(widget, ClockContentWidget)

    def test_standalone_window(self):
        win = VitreClockWindow()
        self.assertIsNotNone(win)
        self.assertEqual(win.content_widget.pages_stack.currentIndex(), 0)

        win_alarm = VitreClockWindow(initial_tab="alarm")
        self.assertEqual(win_alarm.content_widget.pages_stack.currentIndex(), 1)

    def test_shell_integration(self):
        # 1. Single instance apps list
        self.assertIn("vitre-clock", SINGLE_INSTANCE_APPS)

        # 2. SvgIconHelper supports all clock icons
        clock_icon = SvgIconHelper.icon("clock", "#ffffff", 24)
        self.assertFalse(clock_icon.isNull())

        alarm_icon = SvgIconHelper.icon("alarm", "#ffffff", 24)
        self.assertFalse(alarm_icon.isNull())

        stopwatch_icon = SvgIconHelper.icon("stopwatch", "#ffffff", 24)
        self.assertFalse(stopwatch_icon.isNull())

        timer_icon = SvgIconHelper.icon("timer", "#ffffff", 24)
        self.assertFalse(timer_icon.isNull())

        flag_icon = SvgIconHelper.icon("flag", "#ffffff", 24)
        self.assertFalse(flag_icon.isNull())

        # 3. Apps manager recognizes vitre-clock
        apps = apps_manager.get_all_apps()
        clock_app = next((a for a in apps if a.get("id") == "vitre-clock"), None)
        self.assertIsNotNone(clock_app)
        self.assertIn(clock_app.get("name"), ("Clock", "Saat"))


if __name__ == "__main__":
    unittest.main()
