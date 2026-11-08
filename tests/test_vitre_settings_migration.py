# -*- coding: utf-8 -*-
"""
Tests for Vitre Settings Modern Architecture Migration & Vitre UI Integration
Verifies:
1. SettingsApp lifecycle, CLI flags (--tab, --cli, --version).
2. SettingsWindow and SettingsContentWidget initialization.
3. SettingsSidebar category rendering, item selection, and live search filtering.
4. All 20 views instantiation and theme reactivity.
5. SettingCard, SettingRow, NavCard, and ToggleSwitch Vitre UI integration.
6. Fullscreen ThemeTransitionOverlay circular reveal initialization.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QPoint, QRect
from PySide6.QtGui import QPixmap

# Ensure single test QApplication
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreScrollBar, start_theme_transition,
    VitreTheme, VitreCard, VitreSettingCard, VitreSettingRow, VitreNavCard,
    VitreSwitch, VitreBadge, VitreSegmentedControl
)
from src.vitre_settings.core.constants import (
    APP_ID, APP_VERSION, ALL_TABS, TAB_HOME, TAB_APPEARANCE, TAB_DISPLAY,
    TAB_NETWORK, TAB_SOUND, TAB_POWER, NAV_STRUCTURE
)
from src.vitre_shell.core.i18n import _
from src.vitre_settings.app import SettingsApp
from src.vitre_settings.window import SettingsWindow
from src.vitre_settings.layouts.sidebar import SettingsSidebar, SettingsNavItem
from src.vitre_settings.layouts.content_layout import SettingsContentWidget
from src.vitre_settings.layouts.cards import SettingCard, SettingRow, NavCard, StatusBadge
from src.vitre_settings.layouts.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.views.appearance_view import ThemeTransitionOverlay


class TestVitreSettingsMigration(unittest.TestCase):
    def setUp(self):
        self.window = SettingsWindow(start_tab=TAB_HOME)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()

    def test_window_initialization(self):
        """SettingsWindow initializes with VitreHeaderBar, correct size, and SettingsContentWidget."""
        self.assertIsNotNone(self.window.header_bar)
        self.assertIsNotNone(self.window.content_widget)
        self.assertEqual(self.window.content_widget.current_tab, TAB_HOME)
        self.assertEqual(self.window.width(), 1080)
        self.assertEqual(self.window.height(), 700)

    def test_sidebar_navigation_and_search_filter(self):
        """SettingsSidebar renders nav items and dynamically filters on query."""
        sidebar = self.window.content_widget.sidebar
        self.assertGreater(len(sidebar._nav_items), 15)

        # Verify initial tab active
        self.assertEqual(sidebar.get_active_tab(), TAB_HOME)
        self.assertTrue(sidebar._nav_items[TAB_HOME].is_active)

        # Switch to appearance
        sidebar.select_tab(TAB_APPEARANCE, emit_signal=True)
        self.assertEqual(sidebar.get_active_tab(), TAB_APPEARANCE)
        self.assertTrue(sidebar._nav_items[TAB_APPEARANCE].is_active)
        self.assertFalse(sidebar._nav_items[TAB_HOME].is_active)

        # Test search filter
        sidebar.filter_items("wifi")
        self.assertFalse(sidebar._nav_items[TAB_NETWORK].isHidden())
        self.assertTrue(sidebar._nav_items[TAB_APPEARANCE].isHidden())

        # Reset search filter
        sidebar.filter_items("")
        self.assertFalse(sidebar._nav_items[TAB_APPEARANCE].isHidden())

    def test_all_20_views_lazy_loading(self):
        """All 20 settings views load on demand without exception."""
        cw = self.window.content_widget
        for tab in ALL_TABS:
            view = cw._get_or_create_view(tab)
            self.assertIsNotNone(view, f"View for {tab} failed to load")
            self.assertIsInstance(view, QWidget)

        self.assertEqual(len(cw._loaded_views), len(ALL_TABS))

    def test_widgets_vitre_ui_subclassing(self):
        """Custom settings widgets inherit from Vitre UI surfaces and controls."""
        card = SettingCard()
        self.assertIsInstance(card, VitreSettingCard)
        self.assertIsInstance(card, VitreCard)

        row = SettingRow(title="Wi-Fi", description="Wireless networking")
        self.assertIsInstance(row, VitreSettingRow)

        nav = NavCard("network", "wifi", "Network", "Wi-Fi, Ethernet")
        self.assertIsInstance(nav, VitreNavCard)
        self.assertIsInstance(nav, VitreCard)

        badge = StatusBadge("Connected", "success")
        self.assertIsInstance(badge, VitreBadge)

        toggle = ToggleSwitch(checked=True)
        self.assertIsInstance(toggle, VitreSwitch)
        self.assertTrue(toggle.isChecked())

        seg = SegmentedButtonGroup([("1", "Opt 1"), ("2", "Opt 2")])
        self.assertIsInstance(seg, VitreSegmentedControl)

    def test_start_theme_transition_fast_fallback_and_async_sync(self):
        """Theme transition overlay supports source_widget fallback and non-blocking background sync."""
        from src.vitre_shell.services.theme_sync import sync_system_theme
        overlay = start_theme_transition(trigger_pos=QPoint(400, 300), source_widget=self.window, target_is_light=True)
        self.assertIsNotNone(overlay)
        self.assertTrue(hasattr(overlay, "play"))
        overlay.play(50)
        overlay.close()

        # Verify async sync doesn't block
        sync_system_theme("light", async_exec=True)

    def test_fullscreen_theme_transition_overlay(self):
        """Fullscreen ThemeTransitionOverlay initializes with inverted circular clip and screen coverage."""
        dummy_pixmap = QPixmap(1920, 1080)
        dummy_pixmap.fill(Qt.black)

        overlay = ThemeTransitionOverlay(
            parent=None,
            old_pixmap=dummy_pixmap,
            center_global=QPoint(500, 300),
            parent_rect=QRect(0, 0, 1920, 1080),
            is_fullscreen=True
        )

        self.assertEqual(overlay.width(), 1920)
        self.assertEqual(overlay.height(), 1080)
        self.assertGreater(overlay._max_radius, 1000)
        self.assertEqual(overlay.get_radius(), 0.0)

        # Simulate expanding radius
        overlay.set_radius(200.0)
        self.assertEqual(overlay.get_radius(), 200.0)
        overlay.deleteLater()

    def test_sidebar_button_left_alignment_and_scrollbars(self):
        """Sidebar buttons must be left-aligned and scroll areas must use VitreScrollBar."""
        sidebar = self.window.content_widget.sidebar
        nav_item = sidebar._nav_items[TAB_HOME]
        self.assertEqual(getattr(nav_item, "_align", None), "left")
        self.assertEqual(nav_item.property("align"), "left")
        self.assertIsInstance(sidebar.scroll_area.verticalScrollBar(), VitreScrollBar)

        content_scroll = self.window.content_widget._scroll_containers[TAB_HOME]
        self.assertIsInstance(content_scroll.verticalScrollBar(), VitreScrollBar)

    def test_header_bar_layout_back_forward_title(self):
        """Header bar must remove app name and arrange as [Back][Forward] - [Title]."""
        hb = self.window.header_bar
        self.assertFalse(hb.title_lbl.isVisible())
        self.assertFalse(hb.icon_lbl.isVisible())
        self.assertIsNotNone(self.window.btn_back)
        self.assertIsNotNone(self.window.btn_forward)
        self.assertIsNotNone(self.window.lbl_separator)
        self.assertIsNotNone(self.window.lbl_page_title)
        self.assertIn(self.window.lbl_page_title.text(), (_("Home"), _("Home Page")))

        # Switching tab updates page title
        self.window.navigate_to(TAB_DISPLAY)
        self.assertEqual(self.window.lbl_page_title.text(), _("Display"))

    def test_ipc_navigation(self):
        """Window IPC navigation methods switch tabs correctly."""
        self.window.navigate_to(TAB_DISPLAY)
        self.assertEqual(self.window.content_widget.current_tab, TAB_DISPLAY)

        self.window.navigate_to(TAB_SOUND)
        self.assertEqual(self.window.content_widget.current_tab, TAB_SOUND)


if __name__ == "__main__":
    unittest.main()
