# -*- coding: utf-8 -*-
"""
Tests for Quick Settings Vitre UI Migration.
Verifies that:
1. QuickSettingsFlyout inherits from VitreSurface with frosted acrylic base.
2. Sliders (volume and brightness) are VitreSlider instances.
3. QuickTile supports apply_palette and dynamically adapts colors for active/inactive states.
4. QuickSettingsSubPage uses VitreButton for header buttons (back/refresh) and VitreSwitch for toggles.
5. Drill-down subpages (Wifi, Bluetooth, Hotspot, Mirror) cleanly inherit and support apply_palette.
6. StatusPill supports active property ('true'/'false') and theme propagation.
7. Theme changes cleanly propagate across QuickSettingsFlyout, tiles, sliders, and subpages.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSize, QPoint

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_ui import (
    VitreTheme,
    VitreSurface,
    VitreButton,
    VitreSlider,
    VitreSwitch,
    DARK_PALETTE,
    LIGHT_PALETTE,
)
from src.vitre_shell.components.panels.widgets import StatusPill
from src.vitre_shell.components.quick_settings import (
    QuickSettingsFlyout,
    QuickTile,
    QuickSettingsSubPage,
    WifiSubPage,
    BluetoothSubPage,
    HotspotSubPage,
    MirrorSubPage,
)


class DummyBridge:
    def __init__(self):
        self.launched = []
        self.vol = 65
        self.bright = 80
        self.muted = False
        self.wifi_toggled = False
        self.bt_toggled = False

    def launch_app(self, cmd):
        self.launched.append(cmd)

    def set_volume(self, val):
        self.vol = val

    def set_brightness(self, val):
        self.bright = val

    def toggle_mute(self, show_osd=False):
        self.muted = not self.muted

    def toggle_wifi(self):
        self.wifi_toggled = not self.wifi_toggled

    def toggle_bluetooth(self):
        self.bt_toggled = not self.bt_toggled

    def toggle_night_light(self):
        return True

    def set_battery_profile(self, profile):
        pass


class TestQuickSettingsVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_quick_settings_flyout_vitre_surface(self):
        """Verify QuickSettingsFlyout inherits from VitreSurface with frosted glass acrylic base."""
        bridge = DummyBridge()
        flyout = QuickSettingsFlyout(bridge, self.theme)
        flyout.show()

        self.assertIsInstance(flyout, VitreSurface)
        self.assertEqual(flyout.objectName(), "quickSettingsPanel")
        self.assertIsNotNone(flyout.animator)
        self.assertEqual(flyout.width(), 380)

        # Check sliders
        self.assertIsInstance(flyout.vol_slider, VitreSlider)
        self.assertIsInstance(flyout.bright_slider, VitreSlider)

    def test_quick_tiles_vitre_palette_and_states(self):
        """Verify QuickTile updates icon colors according to active state and theme palette."""
        tile = QuickTile("wifi", "Wi-Fi", "Connected", True, self.theme)
        self.assertEqual(tile.objectName(), "quickTileActive")

        # Inactive state
        tile.set_active(False, "Off")
        self.assertEqual(tile.objectName(), "quickTile")

        # Test apply_palette
        pal = VitreTheme.current()
        tile.apply_palette(pal)
        self.assertFalse(tile.icon_lbl.pixmap().isNull())

    def test_subpage_vitre_components(self):
        """Verify QuickSettingsSubPage uses VitreButton and VitreSwitch."""
        subpage = QuickSettingsSubPage("Test", self.theme, has_refresh=True)

        self.assertIsInstance(subpage.btn_back, VitreButton)
        self.assertEqual(subpage.btn_back.variant, "ghost")
        self.assertEqual(subpage.btn_back.size_variant, "icon")

        self.assertIsInstance(subpage.btn_refresh, VitreButton)
        self.assertEqual(subpage.btn_refresh.variant, "ghost")
        self.assertEqual(subpage.btn_refresh.size_variant, "icon")

        self.assertIsInstance(subpage.toggle, VitreSwitch)

        # Test palette application
        pal = VitreTheme.current()
        subpage.apply_palette(pal)
        self.assertFalse(subpage.btn_back.icon().isNull())
        self.assertFalse(subpage.btn_refresh.icon().isNull())

    def test_drilldown_subpages(self):
        """Verify Wifi, Bluetooth, Hotspot, and Mirror subpages inherit and update palette."""
        bridge = DummyBridge()
        flyout = QuickSettingsFlyout(bridge, self.theme)

        self.assertIsInstance(flyout.subpage_wifi, WifiSubPage)
        self.assertIsInstance(flyout.subpage_wifi, QuickSettingsSubPage)
        self.assertIsInstance(flyout.subpage_bt, BluetoothSubPage)
        self.assertIsInstance(flyout.subpage_hotspot, HotspotSubPage)
        self.assertIsInstance(flyout.subpage_mirror, MirrorSubPage)

        # Test subpage navigation
        flyout.show_subpage("wifi")
        self.assertEqual(flyout.current_subpage, "wifi")
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_wifi)

        flyout.go_back()
        self.assertEqual(flyout.current_subpage, "main")
        self.assertEqual(flyout.stack.currentIndex(), 0)

    def test_status_pill_active_state_and_palette(self):
        """Verify StatusPill responds to set_open active property and apply_palette."""
        pill = StatusPill(DummyBridge(), self.theme)

        # Open state
        pill.set_open(True)
        self.assertTrue(pill.is_open)
        self.assertEqual(pill.property("active"), "true")

        # Close state
        pill.set_open(False)
        self.assertFalse(pill.is_open)
        self.assertEqual(pill.property("active"), "false")

        # Palette update
        pal = VitreTheme.current()
        pill.apply_palette(pal)
        self.assertFalse(pill.wifi_icon.pixmap().isNull())

    def test_system_tray_header_has_no_icon(self):
        """The System Tray flyout header shows only the title, without a tray icon."""
        from src.vitre_shell.components.quick_settings import SystemTrayFlyout
        from src.vitre_shell.core.i18n import _

        tray = SystemTrayFlyout(DummyBridge(), self.theme)
        self.assertFalse(hasattr(tray, "header_icon"))
        self.assertEqual(tray.lbl_title.text(), _("System Tray"))

    def test_theme_change_propagation(self):
        """Verify palette changes propagate cleanly through QuickSettingsFlyout."""
        bridge = DummyBridge()
        flyout = QuickSettingsFlyout(bridge, self.theme)
        flyout.show()

        # Dark palette
        flyout.apply_palette(DARK_PALETTE)
        self.assertTrue(flyout.tile_dark.active)

        # Light palette
        flyout.apply_palette(LIGHT_PALETTE)
        self.assertFalse(flyout.tile_dark.active)

        # Restore
        flyout.apply_palette(DARK_PALETTE)


if __name__ == "__main__":
    unittest.main()
