"""
Unit tests for LinOS Settings (linos-settings) Native Application
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

# Ensure QApplication instance exists
app = QApplication.instance() or QApplication(sys.argv)

from src.linos_settings.window import SettingsWindow
from src.linos_settings.widgets import (
    ToggleSwitch, SegmentedButtonGroup, SettingCard, SettingRow,
    StatusBadge, NavCard, DisplayArrangementCanvas, BatteryHistoryGraph,
    LiveVuMeter, VisualKeyboardWidget
)
from src.linos_settings.views import (
    HomeView, NetworkView, BluetoothView, AppearanceView,
    DesktopView, PanelsView, DisplayView, PowerView,
    SoundView, LanguageView, DatetimeView, AboutView
)
from src.linos_shell.core.config import config


class TestLinOSSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = SettingsWindow(start_tab="home")

    def tearDown(self):
        app.processEvents()

    def test_window_creation(self):
        self.assertIsNotNone(self.window)
        self.assertEqual(self.window.stack.count(), 13)  # 12 tabs + 1 search results page

    def test_tab_switching(self):
        tabs = ["network", "bluetooth", "appearance", "desktop", "panels", "display", "power", "sound", "language", "datetime", "about", "home"]
        for tab_id in tabs:
            self.window._select_tab(tab_id)
            self.assertEqual(self.window.current_tab, tab_id)
            idx, _ = self.window._tabs_map[tab_id]
            self.assertEqual(self.window.stack.currentIndex(), idx)

    def test_search_filtering(self):
        # Search for "wifi"
        self.window.search_input.setText("wifi")
        self.assertEqual(self.window.stack.currentIndex(), 12)  # Index 12 is search results
        self.assertGreater(self.window.search_results_layout.count(), 0)

        # Clear search
        self.window.search_input.setText("")
        self.assertEqual(self.window.stack.currentIndex(), 0)  # Reverts to current tab

    def test_toggle_switch(self):
        sw = ToggleSwitch(False)
        self.assertFalse(sw.isChecked())

        toggled_vals = []
        sw.toggled.connect(lambda val: toggled_vals.append(val))

        sw.setChecked(True)
        self.assertTrue(sw.isChecked())
        self.assertEqual(toggled_vals, [True])

        sw.toggle()
        self.assertFalse(sw.isChecked())
        self.assertEqual(toggled_vals, [True, False])

    def test_segmented_button_group(self):
        btn_grp = SegmentedButtonGroup([("a", "Alpha"), ("b", "Beta")], "a")
        self.assertEqual(btn_grp.selected_id(), "a")

        changes = []
        btn_grp.selection_changed.connect(lambda val: changes.append(val))

        btn_grp.set_selected("b")
        self.assertEqual(btn_grp.selected_id(), "b")
        self.assertEqual(changes, ["b"])

    def test_display_canvas(self):
        canvas = DisplayArrangementCanvas(self.window.view_display.displays)
        self.assertEqual(len(canvas.displays), 2)
        canvas.set_selected("display-2")
        self.assertEqual(canvas.selected_id, "display-2")

    def test_battery_graph(self):
        graph = BatteryHistoryGraph([100, 80, 60, 40, 90])
        self.assertEqual(len(graph.history), 5)
        graph.set_history([100, 50, 75])
        self.assertEqual(len(graph.history), 3)

    def test_vu_meter(self):
        vu = LiveVuMeter(20)
        vu.set_level(0.75)
        self.assertAlmostEqual(vu.level, 0.75)
        vu.start_test_animation(100)
        self.assertTrue(vu._is_animating)
        vu.stop_animation()
        self.assertFalse(vu._is_animating)

    def test_visual_keyboard(self):
        vkb = VisualKeyboardWidget("tr-q")
        self.assertEqual(vkb.layout_id, "tr-q")
        vkb.set_layout("tr-f")
        self.assertEqual(vkb.layout_id, "tr-f")
        vkb.highlight_char("A")
        self.assertIn("A", vkb._highlighted_keys)

    def test_all_views_instantiation(self):
        views = [
            HomeView(), NetworkView(), BluetoothView(), AppearanceView(),
            DesktopView(), PanelsView(), DisplayView(), PowerView(),
            SoundView(), LanguageView(), DatetimeView(), AboutView()
        ]
        for v in views:
            self.assertIsNotNone(v)


if __name__ == "__main__":
    unittest.main()
