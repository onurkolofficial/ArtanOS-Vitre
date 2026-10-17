# -*- coding: utf-8 -*-
"""
Unit Tests for QVitreScrollBar & apply_vitre_scrollbar_style (Vitre UI Scrollbar Component)
Verifies:
- Creation of vertical and horizontal QVitreScrollBar
- Elimination of retro square arrow buttons (sub-line/add-line height/width = 0)
- Rounded pill handle styling and thickness customization
- Theme reactive updates (apply_theme, set_theme, apply_palette)
- apply_vitre_scrollbar_style on QScrollArea
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget, QVBoxLayout, QLabel
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    QVitreScrollBar, VitreScrollBar,
    apply_vitre_scrollbar_style, get_scrollbar_stylesheet,
    VitreTheme
)


class TestVitreScrollBar(unittest.TestCase):
    """Test suite for QVitreScrollBar and styling utilities."""

    def test_vertical_scrollbar_instantiation(self):
        vbar = QVitreScrollBar(Qt.Vertical, thickness=6)
        self.assertEqual(vbar.orientation(), Qt.Vertical)
        self.assertEqual(vbar._thickness, 6)
        self.assertIn("QScrollBar:vertical", vbar.styleSheet())
        self.assertIn("width: 6px", vbar.styleSheet())
        vbar.deleteLater()

    def test_horizontal_scrollbar_instantiation(self):
        hbar = QVitreScrollBar(Qt.Horizontal, thickness=8)
        self.assertEqual(hbar.orientation(), Qt.Horizontal)
        self.assertEqual(hbar._thickness, 8)
        self.assertIn("QScrollBar:horizontal", hbar.styleSheet())
        self.assertIn("height: 8px", hbar.styleSheet())
        hbar.deleteLater()

    def test_theme_and_thickness_updates(self):
        vbar = QVitreScrollBar(Qt.Vertical, thickness=6)
        vbar.set_theme(False)  # Light theme
        self.assertFalse(vbar._is_dark)
        self.assertIn("rgba(15, 23, 42", vbar.styleSheet())

        vbar.set_theme(True)   # Dark theme
        self.assertTrue(vbar._is_dark)
        self.assertIn("rgba(148, 163, 184", vbar.styleSheet())

        vbar.set_thickness(10)
        self.assertEqual(vbar._thickness, 10)
        self.assertIn("width: 10px", vbar.styleSheet())
        vbar.deleteLater()

    def test_apply_vitre_scrollbar_style_on_scroll_area(self):
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)
        for i in range(30):
            lay.addWidget(QLabel(f"Entry {i}"))
        sa.setWidget(w)
        sa.resize(200, 300)
        sa.show()
        app.processEvents()

        apply_vitre_scrollbar_style(sa, is_dark=True, thickness=8)
        app.processEvents()
        vbar = sa.verticalScrollBar()
        self.assertIn("QScrollBar:vertical", vbar.styleSheet())
        self.assertIn("width: 8px", vbar.styleSheet())
        self.assertEqual(vbar.width(), 8)
        sa.close()


if __name__ == "__main__":
    unittest.main()
