# -*- coding: utf-8 -*-
"""
Unit tests for standardized VitreBackdrop, VitreBackdropOverlay,
and the Launcher danger_solid power button.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QPainter, QPixmap, QColor

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_ui import (
    VitreTheme,
    VitreButton,
    VitreBackdrop,
    VitreBackdropOverlay,
)
from src.vitre_shell.widgets import FullscreenBlurOverlay
from src.vitre_shell.components.launcher import Launcher


class TestBackdropAndPowerBtn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def setUp(self):
        config.set("theme.backdropHighlight", "subtle", auto_save=False)

    def tearDown(self):
        config.set("theme.backdropHighlight", "subtle", auto_save=False)

    def test_backdrop_level_resolution(self):
        # Default level should be subtle (Görsel 2)
        self.assertEqual(VitreBackdrop.DEFAULT_LEVEL, "subtle")
        self.assertEqual(VitreBackdrop.resolve_level("subtle"), "subtle")
        self.assertEqual(VitreBackdrop.resolve_level("prominent"), "prominent")
        self.assertEqual(VitreBackdrop.resolve_level("medium"), "medium")
        self.assertEqual(VitreBackdrop.resolve_level("none"), "none")
        # Invalid values fallback to default or config
        self.assertEqual(VitreBackdrop.resolve_level("invalid_level"), "subtle")

    def test_backdrop_scrim_colors_light_and_dark(self):
        # Create mock theme objects
        class MockTheme:
            def __init__(self, mode):
                self.mode = mode

        light_theme = MockTheme("light")
        dark_theme = MockTheme("dark")

        # Görsel 2 seviyesi (Default / Subtle): Light mode alpha must be 25
        scrim_light_subtle = VitreBackdrop.get_scrim_color(theme=light_theme, level="subtle")
        self.assertEqual(scrim_light_subtle.red(), 255)
        self.assertEqual(scrim_light_subtle.green(), 255)
        self.assertEqual(scrim_light_subtle.blue(), 255)
        self.assertEqual(scrim_light_subtle.alpha(), 25)

        # Görsel 3 seviyesi (Prominent): Light mode alpha must be 80
        scrim_light_prominent = VitreBackdrop.get_scrim_color(theme=light_theme, level="prominent")
        self.assertEqual(scrim_light_prominent.alpha(), 80)

        # Dark mode tests
        scrim_dark_subtle = VitreBackdrop.get_scrim_color(theme=dark_theme, level="subtle")
        self.assertEqual(scrim_dark_subtle.alpha(), 40)
        scrim_dark_prominent = VitreBackdrop.get_scrim_color(theme=dark_theme, level="prominent")
        self.assertEqual(scrim_dark_prominent.alpha(), 80)

    def test_backdrop_paint_execution(self):
        pixmap = QPixmap(200, 200)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)

        class MockTheme:
            mode = "light"

        # Paint should complete without exceptions
        VitreBackdrop.paint_backdrop(
            painter=painter,
            rect=QRect(0, 0, 200, 200),
            theme=MockTheme(),
            level="subtle",
            blur_enabled=True
        )
        painter.end()

        # Check that pixmap received content
        self.assertFalse(pixmap.isNull())

    def test_backdrop_overlay_widget(self):
        parent = QWidget()
        parent.resize(800, 600)
        overlay = VitreBackdropOverlay(theme=self.theme, parent=parent)
        overlay.sync_geometry()
        self.assertEqual(overlay.geometry(), parent.rect())
        self.assertEqual(overlay.level, "subtle")

        # Check opacity property and aliases
        overlay.backdrop_opacity = 0.5
        self.assertAlmostEqual(overlay.backdrop_opacity, 0.5)
        self.assertAlmostEqual(overlay.blur_opacity, 0.5)

        # FullscreenBlurOverlay backward-compatibility inheritance
        fs_blur = FullscreenBlurOverlay(theme=self.theme, parent=parent)
        self.assertIsInstance(fs_blur, VitreBackdropOverlay)
        self.assertEqual(fs_blur.level, "subtle")

    def test_danger_solid_button_variant(self):
        btn = VitreButton("Test Power", variant="danger_solid")
        # Text/icon color for danger_solid must be white
        text_col = btn._get_text_color()
        self.assertEqual(text_col.name().lower(), "#ffffff")

        # Paint execution
        pix = QPixmap(50, 50)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        btn.resize(50, 50)
        btn.paintEvent(None)
        p.end()

    def test_launcher_power_button(self):
        class MockBridge:
            def __init__(self):
                self.pinned_apps = []
                self.desktop_entries = []

        launcher = Launcher(bridge=MockBridge(), theme=self.theme)
        self.assertTrue(hasattr(launcher, "power_btn"))
        # Power button must be danger_solid variant
        self.assertEqual(launcher.power_btn.variant, "danger_solid")
        self.assertEqual(launcher.power_btn.width(), 38)
        self.assertEqual(launcher.power_btn.height(), 38)

        # Test theme update retains danger_solid and updates smoothly
        class MockPalTheme:
            mode = "light"
            danger = "#ef4444"
            text = "#0f172a"
            text_secondary = "#475569"
            border = "rgba(0,0,0,0.1)"
        launcher.update_theme(MockPalTheme())
        self.assertEqual(launcher.power_btn.variant, "danger_solid")

    def test_backdrop_none_level_early_exit(self):
        """Verifies that LEVEL_NONE paints 0 pixels and does not blur or tint the desktop."""
        from PySide6.QtGui import QImage
        img = QImage(100, 100, QImage.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        VitreBackdrop.paint_backdrop(p, QRect(0, 0, 100, 100), level="none", blur_enabled=True)
        p.end()

        painted = any(img.pixelColor(x, y).alpha() > 0 for x in range(100) for y in range(100))
        self.assertFalse(painted, "paint_backdrop must not paint any pixels when level is 'none'")

    def test_backdrop_highlight_eventbus_reactivity(self):
        """Verifies that VitreBackdropOverlay dynamically updates when backdrop_highlight_changed is emitted."""
        from src.vitre_shell.core.event_bus import bus
        parent = QWidget()
        overlay = FullscreenBlurOverlay(theme=self.theme, parent=parent)

        # Initial level defaults to config (subtle)
        self.assertEqual(overlay.level, "subtle")

        # Live change to prominent
        bus.emit("backdrop_highlight_changed", "prominent")
        self.assertEqual(overlay.level, "prominent")

        # Live change to none
        bus.emit("backdrop_highlight_changed", "none")
        self.assertEqual(overlay.level, "none")

        # Live change back to subtle
        bus.emit("backdrop_highlight_changed", "subtle")
        self.assertEqual(overlay.level, "subtle")

    def test_flyouts_backdrop_integration(self):
        """Verifies that Desktop flyouts (calendar, quick_settings, tray, notifications) trigger blur_overlay."""
        from src.vitre_shell.core.bridge import ServiceBridge
        from src.vitre_shell.main import Desktop

        config.set("theme.backdropHighlight", "prominent")
        d = Desktop(ServiceBridge(), self.theme)
        d.resize(1280, 800)
        d.show()

        # Check default resolved level on blur_overlay
        self.assertEqual(d.blur_overlay.level, "prominent")

        for toggle_fn, name in [
            (d.toggle_calendar, "calendar"),
            (d.toggle_quick_settings, "quick_settings"),
            (d.toggle_tray, "tray"),
            (d.toggle_notifications, "notifications"),
        ]:
            toggle_fn()
            self.app.processEvents()
            self.assertTrue(d.blur_overlay.isVisible(), f"blur_overlay must be visible when {name} opens")
            self.assertEqual(d.blur_overlay.level, "prominent")

        d.deleteLater()


if __name__ == "__main__":
    unittest.main()
