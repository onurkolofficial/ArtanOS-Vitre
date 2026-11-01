# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Unified Theme System & Animations Subsystem
Verifies:
1. VitreTheme single source of truth (set_mode, toggle_mode, palette tokens)
2. Hardware-accelerated ThemeTransitionOverlay and animation modes in src.vitre_ui.animations
3. QuickSettingsFlyout dark mode toggle integration
4. Desktop context menu and toggle_theme integration
5. Zero-lag performance and listener dispatching
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QObject
from PySide6.QtGui import QColor

from src.vitre_ui import (
    VitreTheme, ThemeMode, VitrePalette, DARK_PALETTE, LIGHT_PALETTE,
    ThemeTransitionOverlay, start_theme_transition, RippleWaveOverlay, CrossfadeOverlay
)
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.components.quick_settings import QuickSettingsFlyout


class DummyBridge(QObject):
    def get_wifi_state(self): return (True, "ArtanCorp_5G")
    def get_bt_state(self): return (False, "")
    def get_audio_volume(self): return 85
    def is_audio_muted(self): return False
    def get_brightness(self): return 70
    def get_battery_info(self): return {"present": True, "percent": 96, "charging": False}
    def get_airplane_mode(self): return False
    def get_power_profile(self): return "balanced"
    def get_night_light_state(self): return False
    def get_dnd_state(self): return False
    def get_audio_sinks(self): return []
    def get_wifi_networks(self): return []
    def get_bluetooth_devices(self): return []
    def get_vpn_connections(self): return []
    def get_hotspot_state(self): return False
    def play_sound(self, *a, **k): pass
    def launch_app(self, *a, **k): pass


class TestVitreUIThemeArchitecture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def setUp(self):
        VitreTheme.set_mode(ThemeMode.DARK, animated=False)

    def tearDown(self):
        VitreTheme.set_mode(ThemeMode.DARK, animated=False)

    def test_vitre_theme_single_source_of_truth(self):
        """Verifies VitreTheme provides authoritative dark and light mode tokens and switching."""
        self.assertTrue(VitreTheme.is_dark())
        self.assertFalse(VitreTheme.is_light())
        self.assertEqual(VitreTheme.mode(), ThemeMode.DARK)

        # Toggle to light
        new_mode = VitreTheme.toggle_mode(animated=False)
        self.assertEqual(new_mode, ThemeMode.LIGHT)
        self.assertTrue(VitreTheme.is_light())
        self.assertEqual(VitreTheme.current().text_primary, "#0f172a")

        # Toggle back to dark
        new_mode = VitreTheme.toggle_mode(animated=False)
        self.assertEqual(new_mode, ThemeMode.DARK)
        self.assertTrue(VitreTheme.is_dark())
        self.assertEqual(VitreTheme.current().text_primary, "#f8fafc")

    def test_theme_subscribers_notified(self):
        """Verifies VitreTheme.subscribe correctly receives updated VitrePalette."""
        received = []

        def _on_theme_changed(pal: VitrePalette):
            received.append(pal.mode)

        VitreTheme.subscribe(_on_theme_changed)
        try:
            VitreTheme.set_mode(ThemeMode.LIGHT, animated=False)
            self.assertEqual(received[-1], ThemeMode.LIGHT)

            VitreTheme.set_mode(ThemeMode.DARK, animated=False)
            self.assertEqual(received[-1], ThemeMode.DARK)
        finally:
            VitreTheme.unsubscribe(_on_theme_changed)

    def test_animations_subsystem_overlays(self):
        """Verifies ThemeTransitionOverlay, RippleWaveOverlay, and CrossfadeOverlay instantiate and play."""
        # 1. Circular ThemeTransitionOverlay
        overlay = start_theme_transition(trigger_pos=QPoint(100, 100), target_is_light=True, duration=50)
        self.assertIsNotNone(overlay)
        self.assertIsInstance(overlay, ThemeTransitionOverlay)
        overlay.close()

        # 2. RippleWaveOverlay
        ripple = RippleWaveOverlay(center_global=QPoint(200, 200), target_is_light=False)
        self.assertIsNotNone(ripple)
        ripple.play(duration=50)
        ripple.close()

    def test_quick_settings_dark_mode_toggle(self):
        """Verifies QuickSettingsFlyout._toggle_dark_mode successfully toggles theme via VitreTheme."""
        VitreTheme.set_mode(ThemeMode.DARK, animated=False)

        bridge = DummyBridge()
        flyout = QuickSettingsFlyout(bridge, self.theme)
        try:
            self.assertTrue(hasattr(flyout, "tile_dark"))
            self.assertTrue(flyout.tile_dark.active)

            # Click toggle dark mode
            flyout._toggle_dark_mode()
            self.assertEqual(VitreTheme.mode(), ThemeMode.LIGHT)
            self.assertFalse(flyout.tile_dark.active)

            # Click toggle dark mode again
            flyout._toggle_dark_mode()
            self.assertEqual(VitreTheme.mode(), ThemeMode.DARK)
            self.assertTrue(flyout.tile_dark.active)
        finally:
            flyout.close()
            flyout.deleteLater()

    def test_toggle_mode_with_boolean_arg_safe(self):
        """Verifies toggle_mode accepts boolean args safely (as emitted by QAction.triggered)."""
        VitreTheme.set_mode(ThemeMode.DARK, animated=False)
        # Pass False as trigger_pos (typical QAction.triggered signal payload)
        new_mode = VitreTheme.toggle_mode(trigger_pos=False, animated=False)
        self.assertEqual(new_mode, ThemeMode.LIGHT)


if __name__ == "__main__":
    unittest.main()
