# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Clock Clean Architecture & MVVM Verification.
Verifies the new modular architecture:
- data/models (AlarmItem, WorldCity, LapRecord serialization/deserialization)
- data/storage (ClockStorage atomic persistence operations)
- controllers/ (ClockController, AlarmController, StopwatchController, TimerController)
- views/ (ClockViewWidget, AlarmViewWidget, StopwatchViewWidget, TimerViewWidget, ClockMainView)
- widgets/ (AnalogClockWidget, DigitalClockWidget, StopwatchRingWidget, TimerRingWidget, AlarmCard, WorldCityCard)
- window.py (VitreClockWindow, create_clock_widget)
"""

import sys
import unittest
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.i18n import _
from src.vitre_clock.core.constants import (
    TAB_CLOCK, TAB_ALARM, TAB_STOPWATCH, TAB_TIMER,
    MODE_BOTH, MODE_ANALOG, MODE_DIGITAL
)
from src.vitre_clock.core.time_utils import format_ms, get_relative_time_diff
from src.vitre_clock.data.models import AlarmItem, WorldCity, POPULAR_CITIES, LapRecord
from src.vitre_clock.data.storage import ClockStorage
from src.vitre_clock.controllers import (
    ClockController, AlarmController, StopwatchController, TimerController
)
from src.vitre_clock.views import (
    ClockMainView, ClockContentWidget, ClockViewWidget,
    AlarmViewWidget, StopwatchViewWidget, TimerViewWidget
)
from src.vitre_clock.layouts import (
    AnalogClockWidget, DigitalClockWidget, StopwatchRingWidget, TimerRingWidget,
    AlarmCard, WorldCityCard, AddCityDialog, AlarmEditDialog
)
from src.vitre_clock.window import VitreClockWindow, create_clock_widget
from src.vitre_ui import (
    VitreWindow, VitreSegmentedControl, VitreSwitch, VitreSpinBox,
    VitreTableWidget, VitreBanner, VitreCard, VitreButton
)


class TestClockDataLayer(unittest.TestCase):
    """Tests the models and storage operations."""

    def test_alarm_item_model(self):
        alarm = AlarmItem(
            time_str="08:15",
            label="Sabah Kahvesi",
            enabled=True,
            repeat_days=[0, 1, 2, 3, 4],  # Weekdays
            sound=True
        )
        self.assertEqual(alarm.hour, 8)
        self.assertEqual(alarm.minute, 15)
        self.assertEqual(alarm.repeat_summary(), _("Weekdays"))

        # Serialization & Deserialization
        d = alarm.to_dict()
        self.assertIsInstance(d, dict)
        self.assertEqual(d["time_str"], "08:15")
        self.assertEqual(d["label"], "Sabah Kahvesi")
        self.assertEqual(d["repeat_days"], [0, 1, 2, 3, 4])

        restored = AlarmItem.from_dict(d)
        self.assertEqual(restored.time_str, alarm.time_str)
        self.assertEqual(restored.label, alarm.label)
        self.assertEqual(restored.repeat_days, alarm.repeat_days)

        # Firing evaluation
        now_match = datetime(2026, 10, 26, 8, 15, 0)  # Monday (0)
        self.assertTrue(alarm.should_fire(now_match))

        # Once fired, same day should not fire again
        alarm.mark_fired(now_match)
        self.assertFalse(alarm.should_fire(now_match))

        # Snooze
        alarm.snooze(10)
        self.assertGreater(alarm.snooze_until, 0)

    def test_world_city_model(self):
        city = WorldCity("istanbul", "İstanbul", "Türkiye", 3.0, "🕌")
        self.assertEqual(city.id, "istanbul")
        self.assertEqual(city.offset_hours, 3.0)

        t = city.get_time()
        self.assertIsInstance(t, datetime)

        d = city.to_dict()
        restored = WorldCity.from_dict(d)
        self.assertEqual(restored.id, city.id)
        self.assertEqual(restored.name, city.name)

        # Verify popular catalog contains essentials
        ids = [c.id for c in POPULAR_CITIES]
        self.assertIn("istanbul", ids)
        self.assertIn("london", ids)
        self.assertIn("new_york", ids)
        self.assertIn("tokyo", ids)

    def test_lap_record_model(self):
        lap = LapRecord(lap_num=1, lap_ms=75400, total_ms=75400)
        self.assertEqual(lap.lap_num, 1)
        self.assertEqual(lap.lap_ms, 75400)
        formatted = LapRecord.format_ms(75400)
        self.assertEqual(formatted, "01:15.40")

    def test_clock_storage_persistence(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            orig_cfg = ClockStorage.CONFIG_FILE
            test_file = Path(tmp_dir) / "test_clock_data.json"
            try:
                ClockStorage.CONFIG_FILE = test_file
                # Initial default load
                data = ClockStorage.load()
                self.assertIn("alarms", data)
                self.assertIn("world_cities", data)

                # Mutate and save
                data["world_cities"] = ["istanbul", "paris"]
                saved = ClockStorage.save(data)
                self.assertTrue(saved)
                self.assertTrue(test_file.exists())

                reloaded = ClockStorage.load()
                self.assertEqual(reloaded["world_cities"], ["istanbul", "paris"])
            finally:
                ClockStorage.CONFIG_FILE = orig_cfg


class TestClockControllers(unittest.TestCase):
    """Tests orchestration across controllers."""

    def test_stopwatch_controller(self):
        ctrl = StopwatchController()
        ticks = []
        ctrl.tick.connect(lambda ms, run: ticks.append((ms, run)))

        self.assertFalse(ctrl.is_running)
        ctrl.start()
        self.assertTrue(ctrl.is_running)

        ctrl.pause()
        self.assertFalse(ctrl.is_running)

        # Lap recording
        ctrl.accumulated_ms = 15000
        lap = ctrl.record_lap()
        self.assertIsNotNone(lap)
        self.assertEqual(len(ctrl.laps), 1)

        ctrl.clear_laps()
        self.assertEqual(len(ctrl.laps), 0)

        ctrl.reset()
        self.assertEqual(ctrl.accumulated_ms, 0)

    def test_timer_controller(self):
        ctrl = TimerController()
        ctrl.set_duration(120)
        self.assertEqual(ctrl.total_seconds, 120)
        self.assertEqual(ctrl.remaining_seconds, 120)

        ctrl.start()
        self.assertTrue(ctrl.is_running)

        ctrl.pause()
        self.assertFalse(ctrl.is_running)

        ctrl.reset()
        self.assertEqual(ctrl.remaining_seconds, 120)
        self.assertFalse(ctrl.is_running)

    def test_clock_controller_navigation_and_cities(self):
        ctrl = ClockController()
        tabs_emitted = []
        ctrl.tab_changed.connect(lambda t: tabs_emitted.append(t))

        ctrl.set_tab(TAB_STOPWATCH)
        self.assertEqual(ctrl.current_tab, TAB_STOPWATCH)
        self.assertIn(TAB_STOPWATCH, tabs_emitted)

        # Mode switching
        ctrl.set_display_mode(MODE_DIGITAL)
        self.assertEqual(ctrl.display_mode, MODE_DIGITAL)

        # City add / remove
        initial_count = len(ctrl.world_cities)
        new_city = WorldCity("test_city", "TestCity", "TestLand", 2.0)
        ctrl.add_city(new_city)
        self.assertEqual(len(ctrl.world_cities), initial_count + 1)

        ctrl.remove_city("test_city")
        self.assertEqual(len(ctrl.world_cities), initial_count)


class TestClockViewsAndWindow(unittest.TestCase):
    """Tests the views and standalone window scaffolding."""

    def test_clock_main_view_and_tab_switching(self):
        view = ClockMainView()
        self.assertGreaterEqual(view.pages_stack.count(), 4)
        self.assertIsNotNone(getattr(view, "view_settings", None))

        # Switch tab via nav_switcher
        view.set_tab(TAB_ALARM)
        self.assertEqual(view.pages_stack.currentIndex(), 1)
        self.assertEqual(view.current_tab(), TAB_ALARM)

        view.set_tab(TAB_STOPWATCH)
        self.assertEqual(view.pages_stack.currentIndex(), 2)

        view.set_tab(TAB_TIMER)
        self.assertEqual(view.pages_stack.currentIndex(), 3)

        view.set_tab(TAB_CLOCK)
        self.assertEqual(view.pages_stack.currentIndex(), 0)
        view.deleteLater()

    def test_vitre_clock_window_scaffold(self):
        win = VitreClockWindow()
        self.assertIsInstance(win, VitreWindow)
        self.assertIsInstance(win.content_widget, ClockMainView)
        self.assertFalse(win.is_maximizable())
        self.assertEqual(win.app_id, "vitre-clock")
        win.close()

    def test_create_clock_widget_shell_factory(self):
        w = create_clock_widget()
        self.assertIsInstance(w, ClockContentWidget)
        self.assertIsInstance(w, ClockMainView)
        w.deleteLater()

    def test_vitre_ui_components_usage(self):
        """Verifies authentic Vitre UI components are utilized across Clock screens."""
        win = VitreClockWindow()
        mv = win.content_widget

        # 1. Navigation switcher uses VitreSegmentedControl
        self.assertIsInstance(mv.nav_switcher, VitreSegmentedControl)

        # 2. Clock View
        cv = mv.view_clock
        self.assertIsInstance(cv.mode_switcher, VitreSegmentedControl)
        self.assertIsInstance(cv.btn_add_city, VitreButton)

        # 3. Alarm View
        av = mv.view_alarm
        self.assertIsInstance(av.btn_new, VitreButton)
        self.assertIsInstance(av.ringing_banner, VitreBanner)

        # 4. Stopwatch View
        sv = mv.view_stopwatch
        self.assertIsInstance(sv.btn_start, VitreButton)
        self.assertIsInstance(sv.btn_reset, VitreButton)
        self.assertIsInstance(sv.btn_lap, VitreButton)
        self.assertIsInstance(sv.table_laps, VitreTableWidget)

        # 5. Timer View
        tv = mv.view_timer
        self.assertIsInstance(tv.btn_start, VitreButton)
        self.assertIsInstance(tv.btn_reset, VitreButton)
        self.assertIsInstance(tv.finish_banner, VitreBanner)
        self.assertIsInstance(tv.spin_hrs, VitreSpinBox)
        self.assertIsInstance(tv.spin_mins, VitreSpinBox)
        self.assertIsInstance(tv.spin_secs, VitreSpinBox)

        win.close()


if __name__ == "__main__":
    unittest.main()
