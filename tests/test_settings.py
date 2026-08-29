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

    def test_window_dimensions(self):
        self.assertGreaterEqual(self.window.width(), 840)
        self.assertGreaterEqual(self.window.height(), 520)
        self.assertGreaterEqual(self.window.minimumWidth(), 400)
        self.assertGreaterEqual(self.window.minimumHeight(), 300)
        sidebar = self.window.findChild(object, "settingsSidebar")
        if sidebar:
            self.assertEqual(sidebar.width(), 255)

    def test_window_toggle_maximize(self):
        # Initial state: not custom maximized
        self.assertFalse(self.window._is_custom_maximized)
        init_geo = self.window.geometry()

        # Toggle maximize
        self.window.toggle_maximize()
        self.assertTrue(self.window._is_custom_maximized)

        # Toggle restore
        self.window.toggle_maximize()
        self.assertFalse(self.window._is_custom_maximized)

    def test_calculate_maximized_geometry_panel_modes(self):
        # 1. Dual mode (top panel reservation y=50)
        config.set("panel.mode", "dual")
        config.set("dock.enabled", True)
        rect_dual = self.window._calculate_maximized_geometry()
        self.assertEqual(rect_dual.y(), 50)

        # 2. Single bottom mode (expands all the way to top y=6)
        config.set("panel.mode", "single")
        rect_single = self.window._calculate_maximized_geometry()
        self.assertEqual(rect_single.y(), 6)

        # 3. Bottom alias mode (expands all the way to top y=6)
        config.set("panel.mode", "bottom")
        rect_bottom = self.window._calculate_maximized_geometry()
        self.assertEqual(rect_bottom.y(), 6)

        # 4. Top mode (y=50)
        config.set("panel.mode", "top")
        rect_top = self.window._calculate_maximized_geometry()
        self.assertEqual(rect_top.y(), 50)

        # Restore dual mode
        config.set("panel.mode", "dual")

    def test_apply_blur_setting(self):
        self.window.apply_blur_setting(False)
        self.assertFalse(self.window._blur_enabled)
        self.window.apply_blur_setting(True)
        self.assertTrue(self.window._blur_enabled)

    def test_window_restore_icon(self):
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        pm = SvgIconHelper.pixmap("window_restore", "#ffffff", 16)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 16)
        self.assertEqual(pm.height(), 16)

        icon = SvgIconHelper.icon("window_restore", "#60a5fa", 12)
        self.assertFalse(icon.isNull())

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
