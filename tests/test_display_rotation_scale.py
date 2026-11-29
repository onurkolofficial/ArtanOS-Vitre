# -*- coding: utf-8 -*-
"""Tests for live display rotation and scale application."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.vitre_settings.views import display_view
from src.vitre_settings.views.display_view import DisplayView


def _display() -> dict:
    return {
        "id": "display-1",
        "port": "DP-1",
        "name": "Display 1",
        "num": 1,
        "isPrimary": True,
        "x": 50,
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
        "availableScales": ["%100 (Current)", "%125"],
        "modes": [(1920, 1080, 60)],
    }


class TestDisplayRotationScale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        with patch.object(DisplayView, "_detect_displays_list", return_value=[_display()]):
            self.view = DisplayView()

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        self.app.processEvents()

    def _run_with_capture(self):
        calls = []

        class Result:
            returncode = 0

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            return Result()

        which = lambda name: "/usr/bin/wlr-randr" if name == "wlr-randr" else None
        return calls, patch.object(display_view.shutil, "which", side_effect=which), \
            patch.object(display_view.subprocess, "run", side_effect=fake_run)

    def test_rotation_confirmation_and_ctrl_z_undo(self):
        calls, which_patch, run_patch = self._run_with_capture()
        with which_patch, run_patch:
            self.view.combo_orient.setCurrentIndex(1)
            self.assertEqual(self.view.displays[0]["orientation"], "portrait")
            self.assertIsNotNone(self.view._revert_dialog)

            # Keep, then undo the confirmed change with Ctrl+Z.
            self.view._keep_display_change()
            self.view._undo_last_display_change()

        self.assertEqual(self.view.displays[0]["orientation"], "landscape")
        self.assertIsNone(self.view._revert_dialog)
        self.assertTrue(calls)
        last_transform = calls[-1][calls[-1].index("--transform") + 1]
        self.assertEqual(last_transform, "normal")

    def test_rotation_reverts_after_countdown(self):
        calls, which_patch, run_patch = self._run_with_capture()
        with which_patch, run_patch:
            self.view.combo_orient.setCurrentIndex(1)
            self.view._revert_seconds = 1
            self.view._on_revert_tick()

        self.assertEqual(self.view.displays[0]["orientation"], "landscape")
        self.assertIsNone(self.view._revert_dialog)
        self.assertTrue(calls)

    def test_wlr_randr_state_reports_rotation_and_scale(self):
        payload = """[
          {"name": "DP-1", "transform": "90", "scale": 1.25,
           "modes": [
             {"width": 1920, "height": 1080, "refresh": 60000, "current": true},
             {"width": 1920, "height": 1080, "refresh": 144000}
           ]}
        ]"""
        with patch.object(display_view.shutil, "which", return_value="/usr/bin/wlr-randr"), \
                patch.object(display_view.subprocess, "check_output", return_value=payload):
            state = display_view._query_wlr_output_state()

        self.assertEqual(state["DP-1"]["orientation"], "portrait")
        self.assertEqual(state["DP-1"]["scale"], 1.25)
        self.assertEqual(state["DP-1"]["current"], (1920, 1080, 60.0))
        self.assertIn((1920, 1080, 144.0), state["DP-1"]["modes"])

    def test_orientation_change_applies_transform(self):
        calls, which_patch, run_patch = self._run_with_capture()
        with which_patch, run_patch:
            self.view.combo_orient.setCurrentIndex(1)  # Portrait (90°)

        self.assertEqual(self.view.displays[0]["orientation"], "portrait")
        self.assertTrue(calls)
        self.assertIn("--transform", calls[-1])
        self.assertEqual(calls[-1][calls[-1].index("--transform") + 1], "90")

    def test_scale_change_applies_output_scale(self):
        calls, which_patch, run_patch = self._run_with_capture()
        idx = next(
            i for i in range(self.view.combo_scale.count())
            if self.view.combo_scale.itemData(i) == 125
        )
        with which_patch, run_patch:
            self.view.combo_scale.setCurrentIndex(idx)

        self.assertEqual(self.view.displays[0]["scale"], "%125")
        self.assertTrue(calls)
        self.assertIn("--scale", calls[-1])
        self.assertEqual(calls[-1][calls[-1].index("--scale") + 1], "1.25")


if __name__ == "__main__":
    unittest.main()
