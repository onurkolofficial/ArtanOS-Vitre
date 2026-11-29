# -*- coding: utf-8 -*-
"""Tests for removing simulated mouse/touchpad data."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from src.vitre_shell.services.input_service import input_service
from src.vitre_settings.views.mouse_view import MouseView


class TestMouseNoDemoData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_no_synthetic_devices_when_nothing_is_detected(self):
        with patch("pathlib.Path.exists", return_value=False), \
                patch.object(input_service, "_has_xinput", False):
            devices = input_service.refresh_devices()
        self.assertEqual(devices, [])

    def test_battery_label_has_no_emoji_or_bracket_artifacts(self):
        original = list(input_service._devices)
        input_service._devices = [{
            "id": "mouse-test",
            "name": "Test Mouse",
            "type": "mouse",
            "bus": "usb",
            "connected": True,
            "active": True,
            "battery": 80,
            "port": "USB",
        }]
        try:
            view = MouseView()
            texts = [lbl.text() for lbl in view.findChildren(QLabel)]
            view.close()
            view.deleteLater()
            self.app.processEvents()
        finally:
            input_service._devices = original

        battery_texts = [t for t in texts if "80%" in t]
        self.assertTrue(battery_texts)
        for text in battery_texts:
            self.assertNotIn("🔋", text)
            self.assertNotIn("[]", text)


if __name__ == "__main__":
    unittest.main()
