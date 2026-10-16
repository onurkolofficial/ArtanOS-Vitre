"""
Unit tests for Vitre Settings (vitre-settings) Native Application
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

# Ensure QApplication instance exists
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_settings.window import SettingsWindow
from src.vitre_settings.widgets import (
    ToggleSwitch, SegmentedButtonGroup, SettingCard, SettingRow,
    StatusBadge, NavCard, DisplayArrangementCanvas, BatteryHistoryGraph,
    LiveVuMeter, VisualKeyboardWidget
)
from src.vitre_settings.views import (
    HomeView, NetworkView, BluetoothView, AppearanceView, IconsView,
    DesktopView, PanelsView, DisplayView, MouseView, PowerView,
    SoundView, LanguageView, DatetimeView, UsersView, AboutView,
    ShortcutsView
)
from src.vitre_shell.services.input_service import input_service
from src.vitre_shell.core.config import config


class TestVitreSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = SettingsWindow(start_tab="home")

    def tearDown(self):
        app.processEvents()

    def test_window_creation(self):
        self.assertIsNotNone(self.window)
        self.assertEqual(self.window.stack.count(), 21)  # 20 tabs + 1 search results page

    def test_tab_switching(self):
        tabs = [
            "network", "bluetooth", "appearance", "icons", "desktop", "panels",
            "display", "mouse", "shortcuts", "power", "storage", "sound", "language",
            "datetime", "users", "apps", "app_notifications", "app_permissions", "about", "home"
        ]
        for tab_id in tabs:
            self.window._select_tab(tab_id)
            self.assertEqual(self.window.current_tab, tab_id)
            idx, _ = self.window._tabs_map[tab_id]
            self.assertEqual(self.window.stack.currentIndex(), idx)

    def test_search_filtering(self):
        # Search for "wifi"
        self.window.search_input.setText("wifi")
        self.assertEqual(self.window.stack.currentIndex(), 20)  # Index 20 is search results
        self.assertGreater(self.window.search_results_layout.count(), 0)

        # Search for "mouse" / "fare"
        self.window.search_input.setText("fare")
        self.assertEqual(self.window.stack.currentIndex(), 20)
        self.assertGreater(self.window.search_results_layout.count(), 0)

        # Search for "kısayol" / "shortcut"
        self.window.search_input.setText("kısayol")
        self.assertEqual(self.window.stack.currentIndex(), 20)
        self.assertGreater(self.window.search_results_layout.count(), 0)

        # Search for "simgeler" / "icons"
        self.window.search_input.setText("simgeler")
        self.assertEqual(self.window.stack.currentIndex(), 20)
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
            self.assertEqual(sidebar.width(), 265)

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
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        pm = SvgIconHelper.pixmap("window_restore", "#ffffff", 16)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 16)
        self.assertEqual(pm.height(), 16)

        icon = SvgIconHelper.icon("window_restore", "#60a5fa", 12)
        self.assertFalse(icon.isNull())

    def test_all_views_instantiation(self):
        views = [
            HomeView(), NetworkView(), BluetoothView(), AppearanceView(), IconsView(),
            DesktopView(), PanelsView(), DisplayView(), MouseView(), PowerView(),
            SoundView(), LanguageView(), DatetimeView(), UsersView(), AboutView()
        ]
        for v in views:
            self.assertIsNotNone(v)

    def test_mouse_view_components_and_interactions(self):
        mv = MouseView(theme=self.window.theme)
        self.assertIsNotNone(mv)
        
        # Test sensitivity slider
        mv.slider_mouse_speed.setValue(75)
        self.assertEqual(input_service.mouse_speed, 75)
        self.assertIn("75", mv.lbl_mouse_speed.text())

        # Test double click slider
        mv.slider_dc_speed.setValue(350)
        self.assertEqual(input_service.double_click_speed, 350)
        self.assertIn("350", mv.lbl_dc_speed.text())

        # Test touchpad toggle
        mv.sw_tp_master.setChecked(False)
        self.assertFalse(input_service.touchpad_enabled)
        self.assertFalse(mv.tp_sub_widget.isEnabled())

        mv.sw_tp_master.setChecked(True)
        self.assertTrue(input_service.touchpad_enabled)
        self.assertTrue(mv.tp_sub_widget.isEnabled())

        # Test interactive test widget
        tw = mv.test_widget
        self.assertIsNotNone(tw)
        tw.update_theme("light")
        tw.update_theme("dark")

    def test_input_service_methods(self):
        devs = input_service.refresh_devices()
        self.assertIsInstance(devs, list)
        self.assertGreater(len(devs), 0)

        # Test properties and setters
        input_service.set_mouse_speed(60)
        self.assertEqual(input_service.mouse_speed, 60)

        input_service.set_primary_button("left")
        self.assertEqual(input_service.primary_button, "left")

        input_service.set_mouse_natural_scroll(True)
        self.assertTrue(input_service.mouse_natural_scroll)

        input_service.set_mouse_accel("flat")
        self.assertEqual(input_service.mouse_accel, "flat")

        input_service.set_touchpad_enabled(True)
        self.assertTrue(input_service.touchpad_enabled)

        input_service.set_tap_to_click(True)
        self.assertTrue(input_service.tap_to_click)

        input_service.set_touchpad_natural_scroll(True)
        self.assertTrue(input_service.touchpad_natural_scroll)

        input_service.set_disable_while_typing(True)
        self.assertTrue(input_service.disable_while_typing)

        input_service.set_disable_on_external_mouse(False)
        self.assertFalse(input_service.disable_on_external_mouse)

        input_service.set_scroll_method("two_finger")
        self.assertEqual(input_service.scroll_method, "two_finger")

    def test_cursor_service_and_launch_animation(self):
        from src.vitre_shell.services.cursor_service import cursor_service, CursorThemeType

        # Test all 4 themes produce themed vector cursors with valid pixmaps
        for theme_name in [CursorThemeType.VITRE_DARK, CursorThemeType.VITRE_LIGHT, CursorThemeType.VITRE_WHITE_GLASS, CursorThemeType.VITRE_BLACK_GLASS]:
            cursor_service.set_theme(theme_name)
            self.assertEqual(cursor_service.theme, theme_name)
            cur = cursor_service.cursor("arrow")
            self.assertIsNotNone(cur)
            self.assertFalse(cur.pixmap().isNull(), f"Theme {theme_name}: arrow cursor pixmap should not be null")

            cur_p = cursor_service.cursor("pointer")
            self.assertIsNotNone(cur_p)
            self.assertFalse(cur_p.pixmap().isNull(), f"Theme {theme_name}: pointer cursor pixmap should not be null")

        # Test all standard cursor name mappings resolve to valid QCursor objects
        for shape in [
            "arrow", "pointer", "hand", "ibeam", "size_hor", "size_ver",
            "size_fdiag", "size_bdiag", "size_all", "move", "busy", "wait",
            "forbidden", "not_allowed", "cross"
        ]:
            cur_shape = cursor_service.cursor(shape)
            self.assertIsNotNone(cur_shape, f"Cursor '{shape}' should return a QCursor")

        # Test Qt.CursorShape enum mappings
        for enum_shape in [
            Qt.CursorShape.ArrowCursor, Qt.CursorShape.PointingHandCursor,
            Qt.CursorShape.IBeamCursor, Qt.CursorShape.SizeHorCursor,
            Qt.CursorShape.SizeVerCursor, Qt.CursorShape.SizeFDiagCursor,
            Qt.CursorShape.SizeBDiagCursor, Qt.CursorShape.SizeAllCursor,
            Qt.CursorShape.WaitCursor, Qt.CursorShape.ForbiddenCursor
        ]:
            cur_enum = cursor_service.cursor(enum_shape)
            self.assertIsNotNone(cur_enum)

        # Test size
        cursor_service.set_size(32)
        self.assertEqual(cursor_service.size, 32)

        # Test launch animation start / stop
        cursor_service.set_app_launch_feedback(True)
        cursor_service.start_app_launch_animation(duration_ms=1000, app_name="TestApp")
        self.assertTrue(cursor_service.is_animating)

        cursor_service.stop_app_launch_animation()
        self.assertFalse(cursor_service.is_animating)

    def test_mouse_touchpad_svg_icons(self):
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        for icon_name in ["mouse", "touchpad", "usb", "mouse_pointer", "trackpad"]:
            pm = SvgIconHelper.pixmap(icon_name, "#38bdf8", 20)
            self.assertFalse(pm.isNull(), f"Icon '{icon_name}' should produce a valid pixmap")
            self.assertEqual(pm.width(), 20)
            self.assertEqual(pm.height(), 20)

    def test_user_account_svg_icon(self):
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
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
        from src.vitre_settings.theme_helper import get_theme_tokens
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

    def test_datetime_clock_format_panel_sync(self):
        from src.vitre_shell.widgets import ClockWidget
        from src.vitre_settings.views.datetime_view import DatetimeView

        clock = ClockWidget(self.window.theme)
        dv = DatetimeView(theme=self.window.theme)

        # 1. Test 12-hour toggle
        dv.sw_24h.setChecked(False)
        self.assertEqual(config.get("panel.clockFormat"), "12h")
        txt = clock.text()
        self.assertTrue(any(ind in txt.upper() for ind in ["AM", "PM", "ÖS", "ÖÖ", "Ö"]), f"Expected AM/PM indicator in '{txt}'")

        # 2. Test 24-hour toggle
        dv.sw_24h.setChecked(True)
        self.assertEqual(config.get("panel.clockFormat"), "24h")
        txt_24 = clock.text()
        self.assertFalse("AM" in txt_24 or "PM" in txt_24, f"Expected no AM/PM in '{txt_24}'")

        # 3. Test Date format change
        dv._on_change_date_format("yyyy-MM-dd")
        self.assertEqual(config.get("panel.dateFormat"), "yyyy-MM-dd")
        date_part = clock.text().split("|")[1].strip()
        self.assertEqual(len(date_part.split("-")), 3, f"Expected yyyy-MM-dd in date '{date_part}'")

        # Restore default date format and 24h
        dv._on_change_date_format("dd.MM.yyyy")
        dv.sw_24h.setChecked(True)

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
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.qvitre import QVitrePanel
        from src.vitre_shell.widgets import Dock
        from src.vitre_shell.main import Desktop
        
        t = Theme(config)
        bridge = ServiceBridge()
        
        # Test QVitrePanel single_bottom alignment
        p = QVitrePanel(bridge, t, variant="single_bottom")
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

    def test_dropdown_selectbox(self):
        from src.vitre_settings.widgets.dropdown import QVitreDropDown, VitreSelectBox, QVitreComboDelegate
        from PySide6.QtWidgets import QWidget, QStyleOptionViewItem
        from PySide6.QtCore import QPoint, QRect, QModelIndex
        
        container = QWidget()
        container.resize(400, 300)
        
        combo = QVitreDropDown(theme=self.window.theme, parent=container)
        combo.move(50, 50)
        combo.resize(180, 32)
        combo.addItems(["Seçenek 1 (Standart)", "Seçenek 2 (Genişletilmiş Mod)", "Seçenek 3"])
        
        self.assertEqual(combo.count(), 3)
        self.assertIsInstance(combo.view().itemDelegate(), QVitreComboDelegate)
        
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

    def test_about_view_ai_notice(self):
        """Tests that AboutView renders the AI Notice card properly."""
        from src.vitre_shell.i18n import set_language
        set_language("tr")
        about = AboutView(theme=self.window.theme)
        self.assertIsNotNone(about)
        self.assertEqual(about.sec_ai.text(), "Yapay Zeka")
        
        # Check text in about view
        all_labels = about.findChildren(QLabel)
        texts = [lbl.text() for lbl in all_labels]
        self.assertTrue(any("yapay zeka modelleri kullanılmıştır" in t.lower() for t in texts))

    def test_about_view_system_info_fields_and_no_neofetch(self):
        """Tests that Neofetch dashboard is removed from AboutView and Developer, Country, Packages (dpkg) are present."""
        from src.vitre_shell.i18n import set_language
        from src.vitre_settings.views.about_view import NeofetchCard
        
        set_language("tr")
        about = AboutView(theme=self.window.theme)
        self.assertIsNotNone(about)
        
        # Neofetch card should not be present in layout
        neofetch_cards = about.findChildren(NeofetchCard)
        self.assertEqual(len(neofetch_cards), 0)

        # Labels in Turkish
        all_labels = about.findChildren(QLabel)
        texts = [lbl.text() for lbl in all_labels]
        self.assertTrue(any("Geliştirici:" in t for t in texts))
        self.assertTrue(any("Ülke:" in t for t in texts))
        self.assertTrue(any("Paketler (dpkg):" in t for t in texts))
        self.assertTrue(any("Onur KOL" in t for t in texts))
        self.assertTrue(any("Artan Linux 1.0.0.202610" in t for t in texts))

        # Test English locale translation
        set_language("en")
        about_en = AboutView(theme=self.window.theme)
        labels_en = [lbl.text() for lbl in about_en.findChildren(QLabel)]
        self.assertTrue(any("Developer:" in t for t in labels_en))
        self.assertTrue(any("Country:" in t for t in labels_en))
        self.assertTrue(any("Packages (dpkg):" in t for t in labels_en))
        self.assertTrue(any("Operating System & Software Information" in t for t in labels_en))
        self.assertTrue(any("Hardware & System Specifications" in t for t in labels_en))

        # Reset back to tr
        set_language("tr")

    def test_desktop_view_hide_workspaces_toggle(self):
        """Tests that DesktopView provides 'Masaüstü alanlarını gizle' toggle and syncs with config."""
        desktop = DesktopView(theme=self.window.theme)
        self.assertIsNotNone(desktop)
        self.assertEqual(desktop.sec_mode.text(), "Panel Davranışları")
        self.assertTrue(hasattr(desktop, "sw_hide_workspaces"))

        # Test toggle ON
        desktop.sw_hide_workspaces.setChecked(True)
        self.assertTrue(config.get("panel.hideWorkspaces"))
        self.assertFalse(config.get("panel.showWorkspaces"))

        # Test toggle OFF
        desktop.sw_hide_workspaces.setChecked(False)
        self.assertFalse(config.get("panel.hideWorkspaces"))
        self.assertTrue(config.get("panel.showWorkspaces"))
        desktop.deleteLater()

    def test_shortcuts_view(self):
        """Tests ShortcutsView component, category filters, and live search."""
        shortcuts = ShortcutsView(theme=self.window.theme)
        self.assertIsNotNone(shortcuts)
        self.assertGreater(len(shortcuts._shortcut_rows), 10)

        # Test category filter
        shortcuts._set_category_filter("workspaces")
        self.assertFalse(shortcuts._section_cards["workspaces"].isHidden())
        self.assertTrue(shortcuts._section_cards["system"].isHidden())

        # Test reset to all
        shortcuts._set_category_filter("all")
        self.assertFalse(shortcuts._section_cards["system"].isHidden())

        # Test live search filter
        shortcuts.search_input.setText("terminal")
        self.assertFalse(shortcuts._section_cards["system"].isHidden())
        self.assertTrue(shortcuts._section_cards["sound"].isHidden())

        # Test clearing search
        shortcuts.search_input.setText("")
        self.assertFalse(shortcuts._section_cards["sound"].isHidden())

        # Test theme update
        shortcuts.update_theme(self.window.theme)
        shortcuts.deleteLater()

    def test_display_view_night_light_and_hdr(self):
        """Tests Night Light live slider updates, HDR toggle, overlay, and bridge sync."""
        from src.vitre_shell.services.brightness import brightness_service
        from src.vitre_shell.components.night_light import NightLightOverlay
        from src.vitre_shell.bridge import VitreBridge

        disp_view = DisplayView(theme=self.window.theme)
        self.assertIsNotNone(disp_view)
        self.assertTrue(hasattr(disp_view, "sw_night"))
        self.assertTrue(hasattr(disp_view, "temp_slider"))
        self.assertTrue(hasattr(disp_view, "sw_hdr"))

        # 1. Test Night Light toggle ON
        disp_view.sw_night.setChecked(True)
        self.assertTrue(disp_view.sw_night.isChecked())
        self.assertTrue(brightness_service.night_light_enabled)
        self.assertTrue(config.get("display.nightLight"))
        self.assertFalse(disp_view.row_temp.isHidden())

        # 2. Test Live Temperature change
        # Slider range is 20..90 -> temp_k = v * 50 + 2500
        disp_view.temp_slider.setValue(40)  # 40 * 50 + 2500 = 4500K
        self.assertEqual(brightness_service.night_light_temp, 4500)
        self.assertEqual(config.get("display.nightLightTemp"), 4500)
        self.assertIn("4500K", disp_view.temp_badge.text())

        disp_view.temp_slider.setValue(30)  # 30 * 50 + 2500 = 4000K
        self.assertEqual(brightness_service.night_light_temp, 4000)
        self.assertEqual(config.get("display.nightLightTemp"), 4000)
        self.assertIn("4000K", disp_view.temp_badge.text())

        # 3. Test Night Light toggle OFF
        disp_view.sw_night.setChecked(False)
        self.assertFalse(disp_view.sw_night.isChecked())
        self.assertFalse(brightness_service.night_light_enabled)
        self.assertFalse(config.get("display.nightLight"))
        self.assertTrue(disp_view.row_temp.isHidden())

        # 4. Test HDR Toggle ON
        disp_view.sw_hdr.setChecked(True)
        self.assertTrue(disp_view.sw_hdr.isChecked())
        self.assertTrue(brightness_service.hdr_enabled)
        self.assertTrue(config.get("display.hdr"))
        self.assertEqual(disp_view.val_hw_profile.text(), "BT.2020 Wide Color Gamut (HDR10)")

        # 5. Test HDR Toggle OFF
        disp_view.sw_hdr.setChecked(False)
        self.assertFalse(disp_view.sw_hdr.isChecked())
        self.assertFalse(brightness_service.hdr_enabled)
        self.assertFalse(config.get("display.hdr"))
        self.assertEqual(disp_view.val_hw_profile.text(), "sRGB IEC61966-2.1")

        # 6. Test NightLightOverlay
        overlay = NightLightOverlay()
        self.assertTrue(overlay.testAttribute(Qt.WA_TransparentForMouseEvents))
        overlay.set_night_light(True, 3200)
        self.assertTrue(overlay.enabled)
        self.assertEqual(overlay.temp_k, 3200)
        self.assertFalse(overlay.isHidden())
        overlay.set_night_light(False)
        self.assertFalse(overlay.enabled)
        self.assertTrue(overlay.isHidden())
        overlay.deleteLater()

        # 7. Test VitreBridge toggle_night_light and snapshot
        bridge = VitreBridge()
        is_on = bridge.toggle_night_light()
        self.assertEqual(is_on, brightness_service.night_light_enabled)
        snap = bridge.snapshot()
        self.assertIn("night_light", snap["brightness"])
        self.assertEqual(snap["brightness"]["night_light"], is_on)
        self.assertIn("hdr", snap["brightness"])
        bridge.toggle_night_light()  # Toggle back
        bridge.stop()
        bridge.deleteLater()

        disp_view.deleteLater()

    def test_apps_view_scroll_and_uninstall_vs_disable(self):
        """Tests AppsView detail page scroll reset to top, restore on back, and Uninstall vs Disable button."""
        from src.vitre_settings.views.apps_view import AppsView
        from PySide6.QtWidgets import QScrollArea
        from src.vitre_shell.i18n import set_language

        set_language("tr")

        # 1. Create scroll area hosting AppsView
        scroll_area = QScrollArea()
        scroll_area.resize(800, 600)
        apps_view = AppsView(theme=self.window.theme)
        scroll_area.setWidget(apps_view)
        scroll_area.show()
        app.processEvents()

        # Simulate user scrolling down in the list
        scroll_area.verticalScrollBar().setRange(0, 1000)
        scroll_area.verticalScrollBar().setValue(350)
        self.assertEqual(scroll_area.verticalScrollBar().value(), 350)

        # 2. Open a local app (vitre-notepad)
        local_app = {
            "id": "vitre-notepad.desktop",
            "name": "Not Defteri",
            "exec": "vitre-notepad",
            "category_key": "Utilities",
            "is_disabled": False
        }
        apps_view._open_app_detail(local_app)
        app.processEvents()

        # Check detail page is open
        self.assertEqual(apps_view.stack.currentIndex(), 1)
        # Check scroll position was reset to top (0)
        self.assertEqual(scroll_area.verticalScrollBar().value(), 0)

        # Check action button for local app: Should be visible, "Devre Dışı Bırak"
        self.assertTrue(apps_view.btn_toggle_disabled.isVisible())
        self.assertEqual(apps_view.btn_toggle_disabled.text(), "Devre Dışı Bırak")
        self.assertTrue(apps_view._is_local_app(local_app))
        self.assertFalse(apps_view._is_core_system(local_app))

        # 3. Return back to list
        apps_view._back_to_list()
        app.processEvents()
        self.assertEqual(apps_view.stack.currentIndex(), 0)
        # Check scroll position was restored
        self.assertEqual(scroll_area.verticalScrollBar().value(), 350)

        # 4. Open a core system app (vitre-settings)
        core_app = {
            "id": "vitre-settings.desktop",
            "name": "Ayarlar",
            "exec": "vitre-settings",
            "category_key": "Settings"
        }
        apps_view._open_app_detail(core_app)
        app.processEvents()
        self.assertTrue(apps_view._is_core_system(core_app))
        self.assertFalse(apps_view.btn_toggle_disabled.isVisible())

        # 5. Open a non-local / third-party installed app (firefox)
        third_party_app = {
            "id": "firefox.desktop",
            "name": "Firefox",
            "exec": "firefox",
            "category_key": "Network",
            "is_disabled": False
        }
        apps_view._open_app_detail(third_party_app)
        app.processEvents()
        self.assertFalse(apps_view._is_local_app(third_party_app))
        self.assertFalse(apps_view._is_core_system(third_party_app))
        # Button MUST show "Kaldır" (not "Devre Dışı Bırak")
        self.assertTrue(apps_view.btn_toggle_disabled.isVisible())
        self.assertEqual(apps_view.btn_toggle_disabled.text(), "Kaldır")

        apps_view.deleteLater()
        scroll_area.deleteLater()

    def test_turkish_translations_no_ampersand_mnemonics(self):
        """Tests that Turkish translations do not contain raw '&' which triggers Qt '_' mnemonics."""
        from src.vitre_shell.i18n import set_language
        from src.vitre_locales import _
        from src.vitre_locales.languages.tr import CATALOG

        set_language("tr")

        self.assertEqual(_("Appearance & Themes"), "Görünüm ve Temalar")
        self.assertEqual(_("Font & Size"), "Yazı Tipi ve Boyut")
        self.assertEqual(_("Shell & Behavior"), "Kabuk ve Davranış")
        self.assertEqual(_("Icons & Icon Themes"), "Simgeler ve Simge Paketleri")
        self.assertEqual(_("Performance & Power"), "Performans ve Güç")
        self.assertEqual(_("User Accounts & Security"), "Kullanıcı Hesapları ve Güvenlik")
        self.assertEqual(_("Bluetooth Properties & Protocol"), "Bluetooth Özellikleri ve Protokol")
        self.assertEqual(_("Hardware Information & Wayland Arvit"), "Donanım Bilgileri ve Wayland Arvit")
        self.assertEqual(_("Driver & Package"), "Sürücü ve Paket")
        self.assertEqual(_("Camera & EXIF"), "Kamera ve EXIF")
        self.assertEqual(_("Black & White"), "Siyah ve Beyaz")
        self.assertEqual(_("Stop & Save"), "Durdur ve Kaydet")
        self.assertEqual(_("Uninstall"), "Kaldır")

        # Ensure NO translation value in the Turkish catalog contains raw '&'
        for k, v in CATALOG.items():
            self.assertNotIn("&", v, f"Found raw '&' in translation value for key: {k!r} -> {v!r}")


if __name__ == "__main__":
    unittest.main()



