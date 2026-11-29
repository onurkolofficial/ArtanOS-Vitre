# -*- coding: utf-8 -*-
"""Regression tests for VitreSelectBox popup placement inside the screen."""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication

from src.vitre_ui.controls.selectbox import VitreSelectBox


class TestDropdownPopupGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self):
        if hasattr(self, "combo"):
            self.combo.close()
            self.combo.deleteLater()
        self.app.processEvents()

    def _make_combo(self, x: int, y: int, item_count: int = 40) -> VitreSelectBox:
        combo = VitreSelectBox()
        for i in range(item_count):
            combo.addItem(f"Option {i}")
        combo.setGeometry(x, y, 300, 34)
        combo.show()
        self.app.processEvents()
        self.combo = combo
        return combo

    def _assert_inside(self, rect: QRect, screen: QRect):
        self.assertGreater(rect.width(), 0)
        self.assertGreater(rect.height(), 0)
        self.assertGreaterEqual(rect.left(), screen.left())
        self.assertGreaterEqual(rect.top(), screen.top())
        self.assertLessEqual(rect.right(), screen.right())
        self.assertLessEqual(rect.bottom(), screen.bottom())

    def test_popup_near_middle_stays_on_screen_and_scrolls(self):
        """A long list opened mid-screen must be clamped, not pushed off the top."""
        combo = self._make_combo(100, 350)
        screen = QRect(0, 0, 800, 600)
        rect = combo._calculate_popup_geometry(screen)

        self._assert_inside(rect, screen)
        content_h = 40 * 38 + 14
        self.assertLess(rect.height(), content_h)

    def test_popup_near_top_opens_below(self):
        combo = self._make_combo(100, 20)
        screen = QRect(0, 0, 800, 600)
        rect = combo._calculate_popup_geometry(screen)

        self._assert_inside(rect, screen)
        self.assertGreaterEqual(rect.top(), combo.mapToGlobal(QPoint(0, combo.height())).y())

    def test_popup_near_bottom_opens_above_and_fits(self):
        combo = self._make_combo(100, 550)
        screen = QRect(0, 0, 800, 600)
        rect = combo._calculate_popup_geometry(screen)

        self._assert_inside(rect, screen)
        self.assertLessEqual(rect.bottom(), combo.mapToGlobal(QPoint(0, 0)).y())

    def test_popup_near_right_edge_is_clamped(self):
        combo = self._make_combo(700, 350)
        screen = QRect(0, 0, 800, 600)
        rect = combo._calculate_popup_geometry(screen)

        self._assert_inside(rect, screen)
        self.assertLess(rect.right(), screen.right())


if __name__ == "__main__":
    unittest.main()
