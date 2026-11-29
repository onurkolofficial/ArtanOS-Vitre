# -*- coding: utf-8 -*-
"""Tests for the Make Primary Display switch behaviour."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from src.vitre_settings.views.display_view import DisplayView


def _display(display_id: str, num: int, primary: bool) -> dict:
    return {
        "id": display_id,
        "port": f"DP-{num}",
        "name": f"Display {num}",
        "num": num,
        "isPrimary": primary,
        "x": 50 + num * 40,
        "y": 55,
        "width": 160,
        "height": 95,
        "resolution": "1920x1080",
        "refreshRate": "60 Hz",
        "scale": "%100",
        "orientation": "landscape",
        "brightness": 100,
        "hdr": False,
        "nightLight": False,
        "colorProfile": "sRGB IEC61966-2.1",
        "availableResolutions": ["1920x1080 (Current)"],
        "availableRefreshRates": ["60 Hz"],
        "availableScales": ["%100 (Current)"],
    }


class TestDisplayPrimarySwitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self):
        if hasattr(self, "view"):
            self.view.close()
            self.view.deleteLater()
        self.app.processEvents()

    def _make_view(self, displays):
        with patch.object(DisplayView, "_detect_displays_list", return_value=displays):
            self.view = DisplayView()
        return self.view

    def test_single_display_switch_is_on_and_disabled(self):
        view = self._make_view([_display("display-1", 1, True)])

        self.assertTrue(view.sw_primary.isChecked())
        self.assertFalse(view.sw_primary.isEnabled())
        self.assertTrue(view.displays[0]["isPrimary"])

        # Clicking the row must not bypass the disabled switch.
        QTest.mouseClick(view.row_pri, Qt.LeftButton)
        self.app.processEvents()
        self.assertTrue(view.sw_primary.isChecked())
        self.assertTrue(view.displays[0]["isPrimary"])

    def test_multiple_displays_track_selected_primary(self):
        view = self._make_view([
            _display("display-1", 1, True),
            _display("display-2", 2, False),
        ])

        self.assertTrue(view.sw_primary.isEnabled())
        self.assertTrue(view.sw_primary.isChecked())

        view._on_display_selected("display-2")
        self.assertFalse(view.sw_primary.isChecked())

        view.sw_primary.setChecked(True)
        self.assertTrue(view.displays[1]["isPrimary"])
        self.assertFalse(view.displays[0]["isPrimary"])

    def test_turning_off_primary_promotes_other_display(self):
        view = self._make_view([
            _display("display-1", 1, True),
            _display("display-2", 2, False),
        ])

        view.sw_primary.setChecked(False)

        self.assertFalse(view.displays[0]["isPrimary"])
        self.assertTrue(view.displays[1]["isPrimary"])
        self.assertEqual(
            sum(1 for d in view.displays if d["isPrimary"]),
            1,
        )
        self.assertFalse(view.sw_primary.isChecked())


if __name__ == "__main__":
    unittest.main()
