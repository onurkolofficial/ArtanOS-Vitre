# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Camera Clean Architecture & MVVM Verification.
Verifies the standard Vitre architecture:
- core/ (constants, models, persistence)
- controllers/ (CameraController hardware & simulation orchestration)
- views/ (CameraMainView, VitreCameraContentWidget)
- layouts/ (CameraTopBar, CameraControlsBar, ShutterButton, CameraViewfinder)
- dialogs/ (CameraSettingsDialog)
- window.py (VitreCameraWindow, create_camera_widget)
- app.py (VitreCameraApp lifecycle)
- Backward compatibility shims
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_camera import (
    APP_ID, APP_VERSION,
    VitreCameraApp, VitreCameraWindow,
    CameraMainView, VitreCameraContentWidget, create_camera_widget,
    CameraController, CameraConfig, CameraDeviceItem
)
from src.vitre_camera.core.constants import (
    MODE_PHOTO, MODE_VIDEO, ALL_MODES, ASPECT_RATIO_16_9, ASPECT_RATIO_4_3
)
from src.vitre_camera.layouts import (
    CameraTopBar, CameraControlsBar, ShutterButton, CameraViewfinder
)
from src.vitre_camera.layouts.viewfinder import HAS_VIDEO_SINK, VideoCanvasWidget
from src.vitre_camera.dialogs import CameraSettingsDialog
from src.vitre_ui import VitreWindow, VitreButton, VitreCard, VitreText


class TestCameraArchitecture(unittest.TestCase):
    """Verifies Vitre Camera architectural integrity."""

    def test_constants_and_models(self):
        self.assertEqual(APP_ID, "vitre-camera")
        self.assertIn("1.0.0", APP_VERSION)
        config = CameraConfig()
        self.assertIn(config.mode, ALL_MODES)
        self.assertIn(config.aspect_ratio, [ASPECT_RATIO_16_9, ASPECT_RATIO_4_3])

    def test_camera_controller_simulation(self):
        config = CameraConfig()
        ctrl = CameraController(config)
        self.assertIsNotNone(ctrl.session)
        self.assertFalse(ctrl.is_recording())

        # Test photo path generation
        photo_path = ctrl.capture_photo()
        self.assertTrue(photo_path.endswith(".jpg"))

        # Test simulated photo generator directly
        test_path = Path(photo_path).parent / "test_sim.jpg"
        ctrl._generate_simulated_photo(test_path)
        self.assertTrue(test_path.exists())
        test_path.unlink(missing_ok=True)

    def test_views_and_widgets(self):
        view = CameraMainView()
        self.assertIsNotNone(view.top_bar)
        self.assertIsNotNone(view.viewfinder)
        self.assertIsNotNone(view.controls_bar)

        # Check mode toggle
        view.controls_bar._set_mode(MODE_VIDEO)
        self.assertEqual(view.config.mode, MODE_VIDEO)
        self.assertTrue(view.controls_bar.btn_mode_video.isChecked())

        view.controls_bar._set_mode(MODE_PHOTO)
        self.assertEqual(view.config.mode, MODE_PHOTO)
        self.assertTrue(view.controls_bar.btn_mode_photo.isChecked())

        # The timer button must use the bundled SVG icon; emoji glyphs are
        # missing from some system fonts and render as an empty "[]" box.
        timer_btn = view.top_bar.btn_timer
        self.assertNotIn("⏱", timer_btn.text())
        self.assertFalse(timer_btn.icon().isNull())

    def test_viewfinder_prefers_sink_canvas(self):
        """The wayland-safe QVideoSink surface must be used when available."""
        if not HAS_VIDEO_SINK:
            self.skipTest("QVideoSink is not available")
        view = CameraMainView()
        self.assertIsInstance(view.viewfinder.video_widget, VideoCanvasWidget)
        self.assertIs(view.viewfinder.video_sink, view.viewfinder.video_widget.sink)

    def test_viewfinder_status_transitions(self):
        view = CameraMainView()
        vf = view.viewfinder

        vf._on_camera_status_changed(False)
        self.assertTrue(vf.video_widget.isHidden())
        self.assertFalse(vf.simulated_widget.isHidden())

        vf._on_camera_status_changed(True)
        self.assertFalse(vf.video_widget.isHidden())
        self.assertTrue(vf.simulated_widget.isHidden())

    def test_camera_error_falls_back_to_simulation(self):
        view = CameraMainView()
        vf = view.viewfinder

        vf._on_camera_error("test camera failure")
        self.assertTrue(vf.video_widget.isHidden())
        self.assertFalse(vf.simulated_widget.isHidden())

    def test_window_and_app(self):
        win = VitreCameraWindow()
        self.assertIsInstance(win, VitreWindow)
        self.assertIsInstance(win.content_widget, CameraMainView)

        # Verify factory function
        w_factory = create_camera_widget()
        self.assertIsInstance(w_factory, VitreCameraContentWidget)

        # Verify VitreCameraApp
        camera_app = VitreCameraApp()
        self.assertEqual(camera_app.app_id, APP_ID)
        self.assertFalse(camera_app.single_instance_enabled)


if __name__ == "__main__":
    unittest.main()
