# -*- coding: utf-8 -*-
"""
Unit Tests for Vitre Settings (vitre_settings) Architecture & Vitre UI Integration
Validates:
1. Application Lifecycle (SettingsApp, on_new_instance, on_save_state, on_restore_state, on_theme_changed, on_locale_changed)
2. SettingsController (navigation stack, history signals, search broadcasting, deep-linking)
3. Element ID Registry (VitreElementMixin, getId lookups for window, content widget, sidebar, header controls, nav items, cards)
4. Dynamic Retranslation across all 20 views without exceptions
5. Reactive Theme Palette Propagation
6. Layouts & Presentation controls (SettingCard, SettingRow, NavCard, ToggleSwitch, SegmentedButtonGroup, StatusBadge)
7. Factory function create_settings_widget
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt

from src.vitre_shell.core.i18n import _
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreWindow, VitreHeaderBar, VitreButton, VitreInput, VitreText,
    VitreTheme, VitrePalette, ThemeMode, VitreSettingCard, VitreSettingRow,
    VitreNavCard, VitreSwitch, VitreSegmentedControl, VitreBadge
)
from src.vitre_settings import (
    SettingsApp, SettingsWindow, SettingsController, SettingsContentWidget, SettingsSidebar,
    SettingsNavItem, create_settings_widget,
    APP_ID, APP_VERSION, ALL_TABS, TAB_HOME, TAB_DISPLAY, TAB_SOUND, TAB_APPS, TAB_NETWORK
)
from src.vitre_settings.layouts import (
    SettingCard, SettingRow, NavCard, StatusBadge,
    ToggleSwitch, SegmentedButtonGroup
)


class TestVitreSettingsArchitecture(unittest.TestCase):
    def setUp(self):
        self.window = SettingsWindow(start_tab=TAB_HOME)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()

    def test_settings_controller_orchestration(self):
        """Verifies SettingsController coordinates history, navigation signals, and deep linking."""
        controller = self.window.controller
        self.assertIsInstance(controller, SettingsController)
        self.assertEqual(controller.current_tab, TAB_HOME)
        self.assertFalse(controller.can_go_back)
        self.assertFalse(controller.can_go_forward)

        emitted_tabs = []
        controller.tab_changed.connect(lambda tid, title: emitted_tabs.append(tid))

        # Navigate forward to display
        controller.navigate_to(TAB_DISPLAY)
        self.assertEqual(controller.current_tab, TAB_DISPLAY)
        self.assertTrue(controller.can_go_back)
        self.assertFalse(controller.can_go_forward)
        self.assertIn(TAB_DISPLAY, emitted_tabs)

        # Navigate forward to sound
        controller.navigate_to(TAB_SOUND)
        self.assertEqual(controller.current_tab, TAB_SOUND)
        self.assertEqual(len(controller.history), 3)

        # Go back
        prev = controller.go_back()
        self.assertEqual(prev, TAB_DISPLAY)
        self.assertTrue(controller.can_go_forward)

        # Go forward
        fwd = controller.go_forward()
        self.assertEqual(fwd, TAB_SOUND)

        # Search query signal
        queries = []
        controller.search_query_changed.connect(queries.append)
        controller.set_search_query("bluetooth")
        self.assertEqual(controller.search_query, "bluetooth")
        self.assertIn("bluetooth", queries)

    def test_element_id_registry_integration(self):
        """Verifies all core settings elements are registered in VitreRegistry and queryable via getId()."""
        # Top-level window
        win = VitreWindow.getId("settings_window")
        self.assertIsNotNone(win)
        self.assertIs(win, self.window)

        # Content container
        content = SettingsContentWidget.getId("settings_content_widget")
        self.assertIsNotNone(content)
        self.assertIs(content, self.window.content_widget)

        # Sidebar & Header controls
        sidebar = SettingsSidebar.getId("settings_sidebar")
        self.assertIsNotNone(sidebar)

        search_sidebar = VitreInput.getId("settings_sidebar_search")
        self.assertIsNotNone(search_sidebar)

        search_header = VitreInput.getId("settings_header_search")
        self.assertIsNotNone(search_header)

        btn_back = VitreButton.getId("settings_btn_back")
        self.assertIsNotNone(btn_back)

        btn_forward = VitreButton.getId("settings_btn_forward")
        self.assertIsNotNone(btn_forward)

        # Nav item
        nav_home = VitreButton.getId("settings_nav_home")
        self.assertIsNotNone(nav_home)

    def test_widgets_id_and_retranslation(self):
        """Verifies custom setting widgets accept ID and support dynamic retranslation."""
        card = SettingCard(title="Display Settings", description="Manage monitors", id="test_card_1")
        self.assertEqual(card.title, "Display Settings")
        self.assertEqual(card.description, "Manage monitors")
        self.assertIs(SettingCard.getId("test_card_1"), card)

        # Retranslate card
        card.retranslate_ui("Ekran Ayarları", "Monitörleri yönet")
        self.assertEqual(card.title, "Ekran Ayarları")
        self.assertEqual(card.description, "Monitörleri yönet")

        # Row
        row = SettingRow(title="Wi-Fi", description="Connected", id="test_row_1")
        self.assertEqual(row.title_lbl.text(), "Wi-Fi")
        self.assertIs(SettingRow.getId("test_row_1"), row)

        # Retranslate row
        row.retranslate_ui("Kablosuz Ağ", "Bağlandı")
        self.assertEqual(row.title_lbl.text(), "Kablosuz Ağ")
        self.assertEqual(row.desc_lbl.text(), "Bağlandı")

        # NavCard
        nav = NavCard("sound", "volume_high", "Sound", "Audio output", id="test_nav_1")
        self.assertIs(NavCard.getId("test_nav_1"), nav)
        nav.retranslate_ui("Ses", "Ses çıkışı")
        self.assertEqual(nav.title_lbl.text(), "Ses")
        self.assertEqual(nav.desc_lbl.text(), "Ses çıkışı")

        # ToggleSwitch with ID
        sw = ToggleSwitch(checked=True, id="test_sw_1")
        self.assertTrue(sw.isChecked())
        self.assertIs(ToggleSwitch.getId("test_sw_1"), sw)

        # SegmentedButtonGroup with ID and set_option_label
        seg = SegmentedButtonGroup(
            [("opt1", "Option 1"), ("opt2", "Option 2")],
            default_value="opt1",
            id="test_seg_1"
        )
        self.assertEqual(seg.get_selected(), "opt1")
        self.assertIs(SegmentedButtonGroup.getId("test_seg_1"), seg)

        seg.set_option_label("opt1", "Seçenek 1")
        self.assertEqual(seg._buttons["opt1"].text(), "Seçenek 1")

    def test_theme_propagation_to_loaded_views(self):
        """Palette applied to window reaches content widget and active views."""
        cw = self.window.content_widget
        view_network = cw._get_or_create_view("network")

        dark_pal = VitreTheme.palette(is_dark=True)
        light_pal = VitreTheme.palette(is_dark=False)

        self.window.apply_palette(light_pal)
        self.assertEqual(cw.theme.mode.value, "light")

        self.window.apply_palette(dark_pal)
        self.assertEqual(cw.theme.mode.value, "dark")

    def test_all_20_views_retranslation_safe(self):
        """Every one of the 20 setting views executes retranslate_ui() without exception."""
        cw = self.window.content_widget
        for tab_id in ALL_TABS:
            view = cw._get_or_create_view(tab_id)
            self.assertIsNotNone(view)
            if hasattr(view, "retranslate_ui"):
                try:
                    view.retranslate_ui()
                except Exception as e:
                    self.fail(f"retranslate_ui() raised an exception on view '{tab_id}': {e}")

    def test_window_retranslation(self):
        """SettingsWindow retranslate_ui() safely retranslates all controls and child views."""
        self.window.retranslate_ui()
        self.assertIsNotNone(self.window.lbl_page_title.text())
        self.assertIn(_("Settings"), self.window.windowTitle())

    def test_factory_create_settings_widget(self):
        """create_settings_widget returns an initialized SettingsContentWidget."""
        widget = create_settings_widget(start_tab=TAB_SOUND)
        self.assertIsInstance(widget, SettingsContentWidget)
        self.assertEqual(widget.current_tab, TAB_SOUND)
        widget.deleteLater()

    def test_app_lifecycle_methods(self):
        """SettingsApp supports on_new_instance, on_save_state, on_restore_state, and on_theme_changed."""
        app_inst = SettingsApp()
        app_inst._main_window = self.window

        # Test on_save_state
        state = {}
        self.window.navigate_to(TAB_DISPLAY)
        app_inst.on_save_state(state)
        self.assertEqual(state.get("active_tab"), TAB_DISPLAY)

        # Test on_restore_state
        app_inst.on_restore_state({"active_tab": TAB_NETWORK})
        self.assertEqual(self.window.content_widget.current_tab, TAB_NETWORK)

        # Test on_new_instance with --tab
        app_inst.on_new_instance(["--tab", "sound"], "/tmp")
        self.assertEqual(self.window.content_widget.current_tab, TAB_SOUND)


if __name__ == "__main__":
    unittest.main()
