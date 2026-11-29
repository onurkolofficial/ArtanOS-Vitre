# -*- coding: utf-8 -*-
"""Tests for the Vitre screen mirroring capture pipeline."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from src.vitre_shell.services.mirror_service import MirrorService


class TestMirrorServiceCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.service = MirrorService()

    def tearDown(self):
        self.service.stop()
        self.service.deleteLater()

    def test_wayland_capture_uses_screencopy(self):
        """Wayland capture must request a compositor frame, not QScreen.grabWindow(0)."""
        img = QImage(320, 200, QImage.Format.Format_RGB32)
        img.fill(QColor("#336699"))
        self.service._use_wayland_capture = True

        with patch(
            "src.vitre_screcorder.core.wayland_capture.is_wayland_session",
            return_value=True,
        ), patch(
            "src.vitre_screcorder.core.wayland_capture.capture_via_wlr_screencopy",
            return_value=img,
        ) as screencopy:
            frame = self.service._capture_screen_frame()

        self.assertIsNotNone(frame)
        self.assertTrue(frame.startswith(b"\xff\xd8"))  # JPEG SOI
        self.assertEqual(self.service.resolution, "320x200")
        screencopy.assert_called_once()

    def test_wayland_capture_falls_back_to_frame_when_screencopy_fails(self):
        """A failed screencopy must still produce a valid frame instead of crashing."""
        self.service._use_wayland_capture = True

        with patch(
            "src.vitre_screcorder.core.wayland_capture.is_wayland_session",
            return_value=True,
        ), patch(
            "src.vitre_screcorder.core.wayland_capture.capture_via_wlr_screencopy",
            return_value=None,
        ):
            frame = self.service._capture_screen_frame()

        self.assertIsNotNone(frame)
        self.assertTrue(frame.startswith(b"\xff\xd8"))

    def test_capture_worker_publishes_latest_frame(self):
        """The off-GUI capture worker must publish its JPEG for HTTP clients."""
        self.service._is_active = True
        with patch.object(self.service, "_capture_screen_frame", return_value=b"jpeg-frame"):
            self.service._capture_worker()

        self.assertEqual(self.service.get_latest_frame(), b"jpeg-frame")
        self.assertFalse(self.service._capture_inflight)

    def test_get_latest_frame_never_captures_from_http_thread(self):
        """HTTP handler threads must only read the cached frame."""
        self.service._latest_frame_bytes = b"cached"
        with patch.object(self.service, "_capture_screen_frame") as capture:
            self.assertEqual(self.service.get_latest_frame(), b"cached")
        capture.assert_not_called()


if __name__ == "__main__":
    unittest.main()
