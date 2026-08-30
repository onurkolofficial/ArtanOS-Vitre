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
        self.assertEqual(self.window.stack.count(), 14)  # 13 tabs + 1 search results page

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
        self.assertEqual(self.window.stack.currentIndex(), 13)  # Index 13 is search results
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
        mock_displays = [
            {"id": "display-1", "name": "Display 1", "primary": True, "geometry": (0, 0, 1920, 1080)},
            {"id": "display-2", "name": "Display 2", "primary": False, "geometry": (1920, 0, 1920, 1080)}
        ]
        canvas = DisplayArrangementCanvas(mock_displays)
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

    def test_user_account_svg_icon(self):
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        # Test "user", "users", "user_plus", "user_check"
        for icon_key in ["user", "users", "user_plus", "user_check", "user_shield", "account"]:
            pm = SvgIconHelper.pixmap(icon_key, "#ffffff", 24)
            self.assertFalse(pm.isNull(), f"Icon '{icon_key}' should produce a valid pixmap")
            self.assertEqual(pm.width(), 24)
            self.assertEqual(pm.height(), 24)

            # Test rgba color handling
            pm_rgba = SvgIconHelper.pixmap(icon_key, "rgba(15, 23, 42, 0.75)", 16)
            self.assertFalse(pm_rgba.isNull(), f"Icon '{icon_key}' should handle rgba color string")

    def test_live_theme_switching(self):
        from src.linos_settings.theme_helper import get_theme_tokens
        # Switch to light mode live
        self.window.update_theme("light")
        tokens_light = get_theme_tokens(self.window.theme)
        self.assertTrue(tokens_light["is_light"])
        self.assertEqual(tokens_light["text_main"], "#0f172a")

        # Switch to dark mode live
        self.window.update_theme("dark")
        tokens_dark = get_theme_tokens(self.window.theme)
        self.assertFalse(tokens_dark["is_light"])
        self.assertEqual(tokens_dark["text_main"], "#ffffff")

    def test_nav_button_icons_visibility(self):
        # All nav buttons must have non-null icons whether active or inactive
        for tab_id, btn in self.window.content_widget._nav_buttons.items():
            icon = btn.icon()
            self.assertFalse(icon.isNull(), f"Nav button for tab '{tab_id}' must have a valid icon")
            pm = icon.pixmap(16, 16)
            self.assertFalse(pm.isNull(), f"Nav button icon pixmap for tab '{tab_id}' must not be null")

    def test_datetime_view_seconds_removed(self):
        dv = DatetimeView()
        # Ensure DatetimeView does not contain a toggle switch for showSeconds
        labels = [w.title_lbl.text() for w in dv.findChildren(SettingRow) if hasattr(w, "title_lbl")]
        self.assertFalse(any("saniye" in l.lower() for l in labels), "DatetimeView should not contain seconds setting")
        
        # Verify DesktopView still has seconds setting
        desk_v = DesktopView()
        desk_labels = [w.title_lbl.text() for w in desk_v.findChildren(SettingRow) if hasattr(w, "title_lbl")]
        self.assertTrue(any("saniye" in l.lower() for l in desk_labels), "DesktopView must keep seconds setting")

    def test_panel_app_alignment_and_marquee_layer(self):
        from src.linos_shell.theme import Theme
        from src.linos_shell.bridge import ServiceBridge
        from src.linos_shell.qlinos import QLinOSPanel
        from src.linos_shell.widgets import Dock
        from src.linos_shell.main import Desktop
        
        t = Theme(config)
        bridge = ServiceBridge()
        
        # Test QLinOSPanel single_bottom alignment
        p = QLinOSPanel(bridge, t, variant="single_bottom")
        config.set("panel.dockWidth", "full")
        
        for align in ["left", "center", "right"]:
            config.set("panel.appAlign", align)
            p.update_alignment()
            dock_idx = p.layout().indexOf(p.dock_container)
            self.assertGreater(dock_idx, 0)
            if align == "left":
                self.assertEqual(p.layout().stretch(dock_idx - 1), 0)
                self.assertEqual(p.layout().stretch(dock_idx + 1), 1)
            elif align == "center":
                self.assertEqual(p.layout().stretch(dock_idx - 1), 1)
                self.assertEqual(p.layout().stretch(dock_idx + 1), 1)
            elif align == "right":
                self.assertEqual(p.layout().stretch(dock_idx - 1), 1)
                self.assertEqual(p.layout().stretch(dock_idx + 1), 0)
        
        # Test Dock alignment in dual mode
        d = Dock(bridge, t)
        for align in ["left", "center", "right"]:
            config.set("panel.appAlign", align)
            d.update_alignment()
            if align == "left":
                self.assertEqual(d.main_layout.stretch(0), 0)
                self.assertEqual(d.main_layout.stretch(2), 1)
            elif align == "center":
                self.assertEqual(d.main_layout.stretch(0), 1)
                self.assertEqual(d.main_layout.stretch(2), 1)
            elif align == "right":
                self.assertEqual(d.main_layout.stretch(0), 1)
                self.assertEqual(d.main_layout.stretch(2), 0)

        # Test Desktop marquee rubber_band parent is shortcuts layer (underneath windows & panels)
        desktop = Desktop(bridge, t)
        self.assertEqual(desktop.rubber_band.parent(), desktop.shortcuts)
        desktop.close()

    def test_linos_dropdown_selectbox(self):
        from src.linos_settings.widgets.dropdown import QLinOSDropDown, LinOSSelectBox, QLinOSComboDelegate
        from PySide6.QtWidgets import QWidget, QStyleOptionViewItem
        from PySide6.QtCore import QPoint, QRect, QModelIndex
        
        container = QWidget()
        container.resize(400, 300)
        
        combo = QLinOSDropDown(theme=self.window.theme, parent=container)
        combo.move(50, 50)
        combo.resize(180, 32)
        combo.addItems(["Seçenek 1 (Standart)", "Seçenek 2 (Genişletilmiş Mod)", "Seçenek 3"])
        
        self.assertEqual(combo.count(), 3)
        self.assertIsInstance(combo.view().itemDelegate(), QLinOSComboDelegate)
        
        # Test delegate sizeHint (minimum height 36px)
        opt = QStyleOptionViewItem()
        opt.rect = QRect(0, 0, 180, 20)
        idx = combo.model().index(0, 0)
        sh = combo.view().itemDelegate().sizeHint(opt, idx)
        self.assertGreaterEqual(sh.height(), 36)
        self.assertGreaterEqual(sh.width(), 240)
        
        # Test showPopup positioning below combobox
        container.show()
        combo.showPopup()
        popup = combo.view().window()
        self.assertIsNotNone(popup)
        
        # Popup should open with width >= combobox width
        self.assertGreaterEqual(popup.width(), combo.width())
        self.assertGreaterEqual(popup.height(), 36)
        
        # Test theme switching
        combo.update_theme("light")
        combo.update_theme("dark")
        container.close()


if __name__ == "__main__":
    unittest.main()
