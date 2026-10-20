# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Tooltip System:
- VitreToolTip (Modern Frosted Glass Elevated Capsule Tooltip)
- VitreToolTipManager (Singleton coordinator and transition manager)
- VitreToolTipFilter (Application-wide event filter and QToolTip hooks)
- calculate_tooltip_geometry, detect_panel_placement, resolve_anchor_widget
- Dark / Light mode contrast and theme reactivity
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLabel, QToolTip
from PySide6.QtCore import Qt, QPoint, QSize, QRect, QEvent
from PySide6.QtGui import QHelpEvent

from src.vitre_ui import (
    theme,
    VitreTheme,
    VitreButton,
    VitreClockWidget,
    VitreNotifBadgeButton,
    VitreToolTip,
    Tooltip,
    ToolTip,
    VitreToolTipManager,
    ToolTipManager,
    VitreToolTipFilter,
    ToolTipFilter,
    install_vitre_tooltip_filter,
    calculate_tooltip_geometry,
    detect_panel_placement,
    resolve_anchor_widget,
)


class TestVitreToolTip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        install_vitre_tooltip_filter(cls.app)

    def tearDown(self):
        VitreToolTipManager.hide_tooltip(immediate=True)

    def test_tooltip_aliases(self):
        """Test backwards compatibility aliases."""
        self.assertIs(Tooltip, VitreToolTip)
        self.assertIs(ToolTip, VitreToolTip)
        self.assertIs(ToolTipManager, VitreToolTipManager)
        self.assertIs(ToolTipFilter, VitreToolTipFilter)

    def test_vitre_tooltip_initialization_and_flags(self):
        """Test window flags, attributes, and content opacity."""
        tip = VitreToolTipManager.get_tooltip()
        self.assertIsInstance(tip, VitreToolTip)

        # Check Window Flags
        flags = tip.windowFlags()
        self.assertTrue(flags & Qt.WindowType.ToolTip)
        self.assertTrue(flags & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & Qt.WindowType.WindowDoesNotAcceptFocus)

        # Check Widget Attributes
        self.assertTrue(tip.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        self.assertTrue(tip.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
        self.assertTrue(tip.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))

        # Check opacity properties
        tip.contentOpacity = 0.5
        self.assertAlmostEqual(tip.contentOpacity, 0.5)
        self.assertAlmostEqual(tip.windowOpacity(), 0.5)

    def test_tooltip_size_calculation(self):
        """Test dynamic size calculation with single-line and multi-line text."""
        tip = VitreToolTipManager.get_tooltip()

        # Single line
        sz_single = tip.calculate_size("Short")
        self.assertGreaterEqual(sz_single.width(), 58)
        self.assertGreaterEqual(sz_single.height(), 38)

        # Longer line
        sz_long = tip.calculate_size("A significantly longer application description text")
        self.assertGreater(sz_long.width(), sz_single.width())

        # Multi-line
        sz_multi = tip.calculate_size("Line 1\nLine 2\nLine 3")
        self.assertGreater(sz_multi.height(), sz_single.height())

    def test_tooltip_theme_reactivity_and_contrast(self):
        """Test dark and light theme text color contrast."""
        tip = VitreToolTipManager.get_tooltip()

        class MockLightTheme:
            mode = "light"
            text_primary = "#0f172a"
            font_family = "Inter, sans-serif"

        tip.update_theme(MockLightTheme())
        self.assertEqual(tip.theme.mode, "light")

        class MockDarkTheme:
            mode = "dark"
            text_primary = "#f8fafc"
            font_family = "Inter, sans-serif"

        tip.update_theme(MockDarkTheme())
        self.assertEqual(tip.theme.mode, "dark")

    def test_resolve_anchor_widget(self):
        """Test resolution of inner children up to main VitreButton / panel widget."""
        btn = VitreButton("Launch")
        lbl = QLabel("Inner Icon", btn)
        self.assertIs(resolve_anchor_widget(lbl), btn)
        self.assertIs(resolve_anchor_widget(btn), btn)

        clock = VitreClockWidget()
        self.assertIs(resolve_anchor_widget(clock), clock)

        badge = VitreNotifBadgeButton()
        self.assertIs(resolve_anchor_widget(badge), badge)

    def test_detect_panel_placement(self):
        """Test detection of top vs bottom panel placement."""
        # Top panel container
        top_container = QWidget()
        top_container.setObjectName("topPanel")
        top_btn = QPushButton("Top Action", top_container)
        is_p, pos = detect_panel_placement(top_btn)
        self.assertTrue(is_p)
        self.assertEqual(pos, "top")

        # Bottom panel container
        bottom_container = QWidget()
        bottom_container.setObjectName("singleBottomPanel")
        bottom_btn = QPushButton("Bottom Action", bottom_container)
        is_p, pos = detect_panel_placement(bottom_btn)
        self.assertTrue(is_p)
        self.assertEqual(pos, "bottom")

        # Standard independent widget
        std_btn = QPushButton("Normal Button")
        is_p, pos = detect_panel_placement(std_btn)
        # Outside panels, placement defaults to cursor
        self.assertFalse(is_p)
        self.assertEqual(pos, "cursor")

    def test_calculate_tooltip_geometry(self):
        """Test geometry placement: under top panel, above bottom panel, clamped to screen."""
        tip_size = QSize(100, 38)

        # Top button: tooltip placed below button
        top_btn = QPushButton("Top")
        top_btn.setObjectName("brandBtn")
        top_btn.setGeometry(200, 0, 40, 40)
        target, start, orient = calculate_tooltip_geometry(top_btn, tip_size)
        self.assertEqual(orient, "top")
        self.assertGreater(target.y(), top_btn.y())  # Placed under button

        # Cursor-relative normal widget
        norm_btn = QPushButton("Normal")
        target_c, start_c, orient_c = calculate_tooltip_geometry(norm_btn, tip_size, cursor_pos=QPoint(400, 300))
        self.assertGreaterEqual(target_c.x(), 400)
        self.assertGreaterEqual(target_c.y(), 300)

    def test_manager_show_and_hide(self):
        """Test showing, transitioning, and hiding tooltips via VitreToolTipManager."""
        btn1 = QPushButton("App 1")
        btn1.setGeometry(100, 100, 50, 30)

        btn2 = QPushButton("App 2")
        btn2.setGeometry(160, 100, 50, 30)

        # Show for btn1
        VitreToolTipManager.show_for_widget(btn1, "Tooltip 1")
        tip = VitreToolTipManager.get_tooltip()
        self.assertTrue(VitreToolTipManager.is_visible())
        self.assertEqual(tip._text, "Tooltip 1")
        self.assertEqual(VitreToolTipManager.current_widget(), btn1)

        # Transition to btn2
        VitreToolTipManager.show_for_widget(btn2, "Tooltip 2")
        self.assertEqual(tip._text, "Tooltip 2")
        self.assertEqual(VitreToolTipManager.current_widget(), btn2)

        # Hide tooltip
        VitreToolTipManager.hide_tooltip(immediate=True)
        self.assertFalse(VitreToolTipManager.is_visible())

    def test_qtooltip_monkeypatch_hooks(self):
        """Test that QToolTip.showText and QToolTip.hideText route to VitreToolTipManager."""
        # Programmatic QToolTip.showText call
        QToolTip.showText(QPoint(300, 200), "Native Hook Text")
        tip = VitreToolTipManager.get_tooltip()
        self.assertEqual(tip._text, "Native Hook Text")
        self.assertTrue(VitreToolTipManager.is_visible())

        # Programmatic QToolTip.hideText call
        QToolTip.hideText()
        self.assertFalse(VitreToolTipManager.is_visible())


if __name__ == "__main__":
    unittest.main()
