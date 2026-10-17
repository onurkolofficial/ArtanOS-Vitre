# -*- coding: utf-8 -*-
"""
Tests for Responsive Layout System, Segmented Controls, and Window Sizing Constraints.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QBoxLayout
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QResizeEvent

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    Breakpoint,
    VitreBreakpoint,
    VitreResponsiveMixin,
    VitreAdaptiveContainer,
    QVitreSegmentedControl,
    VitreWindow,
    SvgIconHelper,
)


class TestBreakpointSystem(unittest.TestCase):
    """Tests the Breakpoint enum and its helper methods."""

    def test_breakpoint_from_width(self):
        self.assertEqual(Breakpoint.from_width(320), Breakpoint.COMPACT)
        self.assertEqual(Breakpoint.from_width(479), Breakpoint.COMPACT)
        self.assertEqual(Breakpoint.from_width(480), Breakpoint.MEDIUM)
        self.assertEqual(Breakpoint.from_width(767), Breakpoint.MEDIUM)
        self.assertEqual(Breakpoint.from_width(768), Breakpoint.EXPANDED)
        self.assertEqual(Breakpoint.from_width(1023), Breakpoint.EXPANDED)
        self.assertEqual(Breakpoint.from_width(1024), Breakpoint.LARGE)
        self.assertEqual(Breakpoint.from_width(1920), Breakpoint.LARGE)

    def test_breakpoint_comparisons(self):
        self.assertTrue(Breakpoint.COMPACT < Breakpoint.MEDIUM)
        self.assertTrue(Breakpoint.MEDIUM < Breakpoint.EXPANDED)
        self.assertTrue(Breakpoint.EXPANDED < Breakpoint.LARGE)

        self.assertTrue(Breakpoint.LARGE >= Breakpoint.EXPANDED)
        self.assertTrue(Breakpoint.MEDIUM >= Breakpoint.MEDIUM)
        self.assertTrue(Breakpoint.MEDIUM <= Breakpoint.LARGE)

    def test_breakpoint_convenience_flags(self):
        self.assertTrue(Breakpoint.COMPACT.is_compact)
        self.assertFalse(Breakpoint.MEDIUM.is_compact)
        self.assertTrue(Breakpoint.MEDIUM.is_medium)
        self.assertTrue(Breakpoint.EXPANDED.is_expanded)
        self.assertTrue(Breakpoint.LARGE.is_expanded)


class TestAdaptiveContainer(unittest.TestCase):
    """Tests the VitreAdaptiveContainer orientation and child visibility adaptation."""

    def test_adaptive_container_visibility_and_orientation(self):
        container = VitreAdaptiveContainer(auto_orientation=True, threshold_breakpoint=Breakpoint.MEDIUM)

        w1 = QLabel("Main Content")
        w2 = QLabel("Sidebar")
        container.add_widget(w1)
        container.add_widget(w2, min_breakpoint=Breakpoint.EXPANDED)

        # Force compact width
        container.resize(400, 300)
        container.check_breakpoint(400)
        self.assertEqual(container.current_breakpoint(), Breakpoint.COMPACT)
        self.assertTrue(w2.isHidden())
        self.assertEqual(container._main_layout.direction(), QBoxLayout.Direction.TopToBottom)

        # Force expanded width
        container.resize(800, 500)
        container.check_breakpoint(800)
        self.assertEqual(container.current_breakpoint(), Breakpoint.EXPANDED)
        self.assertFalse(w2.isHidden())
        self.assertEqual(container._main_layout.direction(), QBoxLayout.Direction.LeftToRight)


class TestVitreWindowResponsiveAndConstraints(unittest.TestCase):
    """Tests VitreWindow integration with responsive system and minimum size propagation."""

    def test_window_responsive_breakpoint(self):
        win = VitreWindow(title="Test Window", width=500, height=400, min_width=320, min_height=200)
        self.assertEqual(win.current_breakpoint(), Breakpoint.MEDIUM)

        events = []
        win.breakpoint_changed.connect(lambda old_bp, new_bp: events.append((old_bp, new_bp)))

        # Simulate resize event to compact
        win.resize(400, 400)
        win.check_breakpoint(400)
        self.assertEqual(win.current_breakpoint(), Breakpoint.COMPACT)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0], ("medium", "compact"))
        win.close()

    def test_window_content_widget_min_size_propagation(self):
        win = VitreWindow(title="Constraint Window", min_width=200, min_height=150)
        content = QWidget()
        content.setMinimumSize(350, 450)
        win.set_content_widget(content)

        # Minimum width and height must at least match the content widget + header bar
        self.assertGreaterEqual(win.minimumWidth(), 350)
        self.assertGreaterEqual(win.minimumHeight(), 450)
        win.close()


class TestSegmentedControlAndHistoryIcon(unittest.TestCase):
    """Tests QVitreSegmentedControl custom sizing and the history icon."""

    def test_segmented_control_custom_sizing(self):
        seg = QVitreSegmentedControl(font_size=9, item_padding=18, min_item_width=90)
        seg.add_segment("std", "Standard")
        seg.add_segment("sci", "Scientific")

        btn_std = seg._buttons["std"]
        self.assertGreaterEqual(btn_std.minimumWidth(), 90)
        self.assertEqual(btn_std.font().pointSize(), 9)

        # Test switching
        seg.set_selected("sci")
        self.assertEqual(seg.current_id(), "sci")

    def test_history_icon_generation(self):
        icon = SvgIconHelper.get_icon("history")
        self.assertFalse(icon.isNull(), "History SVG icon should successfully generate a non-null QIcon")


if __name__ == "__main__":
    unittest.main()
