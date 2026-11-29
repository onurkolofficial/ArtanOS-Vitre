# -*- coding: utf-8 -*-
"""Tests for dynamic display-management mode options."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.vitre_settings.views import display_view
from src.vitre_settings.views.display_view import DisplayView


def _display(num: int, primary: bool = False) -> dict:
    return {
        "id": f"display-{num}",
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
        "modes": [(1920, 1080, 60)],
    }


class TestDisplayModeOptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def _make_view(self, displays):
        with patch.object(DisplayView, "_detect_displays_list", return_value=displays):
            self.view = DisplayView()
        return self.view

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        self.app.processEvents()

    def test_only_display_options_follow_monitor_count(self):
        view = self._make_view([_display(1, True), _display(2), _display(3)])
        data = [view.combo_mode.itemData(i) for i in range(view.combo_mode.count())]

        self.assertEqual(view.combo_mode.count(), 5)
        self.assertEqual(data[:2], ["extend", "duplicate"])
        self.assertIn("only:display-1", data)
        self.assertIn("only:display-2", data)
        self.assertIn("only:display-3", data)
        self.assertIn("3", view.combo_mode.itemText(4))

    def test_single_monitor_has_one_only_option(self):
        view = self._make_view([_display(1, True)])
        data = [view.combo_mode.itemData(i) for i in range(view.combo_mode.count())]

        self.assertEqual(view.combo_mode.count(), 3)
        self.assertEqual(data[2], "only:display-1")

    def test_only_mode_disables_other_outputs(self):
        view = self._make_view([_display(1, True), _display(2)])
        calls = []

        class Result:
            returncode = 0

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            return Result()

        with patch.object(display_view.shutil, "which", return_value="/usr/bin/wlr-randr"), \
                patch.object(display_view.subprocess, "run", side_effect=fake_run):
            self.assertTrue(view._apply_display_mode("only:display-2"))

        self.assertTrue(any("--off" in cmd for cmd in calls))
        on_cmd = next(cmd for cmd in calls if "--on" in cmd)
        self.assertIn("DP-2", on_cmd)
        self.assertTrue(view.displays[1]["isPrimary"])
        self.assertFalse(view.displays[0]["isPrimary"])

    def test_duplicate_mode_sets_same_position(self):
        view = self._make_view([_display(1, True), _display(2)])
        calls = []

        class Result:
            returncode = 0

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            return Result()

        with patch.object(display_view.shutil, "which", return_value="/usr/bin/wlr-randr"), \
                patch.object(display_view.subprocess, "run", side_effect=fake_run):
            self.assertTrue(view._apply_display_mode("duplicate"))

        self.assertEqual(len(calls), 2)
        self.assertTrue(all("0,0" in cmd for cmd in calls))


if __name__ == "__main__":
    unittest.main()
