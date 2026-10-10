# -*- coding: utf-8 -*-
"""
Unit tests for Vitre Camera (vitre-camera)
Tests data models, hardware/simulation capture controller, UI widgets,
settings dialog, standalone window, and system shell integration.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QKeyCombination

from src.vitre_camera.models import CameraConfig, CameraDeviceItem, get_default_photo_dir, get_default_video_dir
from src.vitre_camera.controller import CameraController
from src.vitre_camera.widgets.viewfinder import CameraViewfinder, GridOverlay, FlashOverlay
from src.vitre_camera.widgets.top_bar import CameraTopBar
from src.vitre_camera.widgets.controls_bar import CameraControlsBar, ShutterButton
from src.vitre_camera.widgets.settings_dialog import CameraSettingsDialog
from src.vitre_camera.window import VitreCameraWindow, VitreCameraContentWidget, create_camera_widget
from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.dialog import QVitreDialog

# Ensure QApplication exists for GUI components
app = QApplication.instance() or QApplication(sys.argv)


class TestCameraModels(unittest.TestCase):
    """Tests CameraConfig and CameraDeviceItem data models."""

    def test_default_directories(self):
        p_dir = get_default_photo_dir()
        v_dir = get_default_video_dir()
        self.assertTrue(p_dir.exists())
        self.assertTrue(v_dir.exists())

    def test_camera_config_defaults_and_save(self):
        cfg = CameraConfig()
        self.assertIn(cfg.mode, ("photo", "video"))
        self.assertIn(cfg.aspect_ratio, ("16:9", "4:3"))
        self.assertIn(cfg.timer_seconds, (0, 3, 5, 10))

        # Test mutating and saving
        orig_timer = cfg.timer_seconds
        cfg.timer_seconds = 5
        saved = cfg.save()
        self.assertTrue(saved)

        # Reload
        cfg2 = CameraConfig()
        self.assertEqual(cfg2.timer_seconds, 5)

        # Revert
        cfg.timer_seconds = orig_timer
        cfg.save()

    def test_camera_device_item(self):
        item = CameraDeviceItem(
            device_id="usb_cam_01",
            description="USB Webcam Pro",
            is_default=True,
            is_usb=True,
            is_wireless=False,
            position="front",
            formats=["1920x1080 @ 30fps"]
        )
        self.assertEqual(item.device_id, "usb_cam_01")
        self.assertTrue(item.is_usb)
        self.assertTrue(item.is_default)
        self.assertEqual(item.position, "front")
        self.assertEqual(len(item.formats), 1)


class TestCameraController(unittest.TestCase):
    """Tests CameraController hardware/simulation operations."""

    def setUp(self):
        self.cfg = CameraConfig()
        self.controller = CameraController(self.cfg)

    def test_device_discovery(self):
        devs = self.controller.get_available_devices()
        self.assertIsInstance(devs, list)

        mics = self.controller.get_available_audio_inputs()
        self.assertIsInstance(mics, list)

    def test_photo_capture(self):
        from PySide6.QtCore import QEventLoop, QTimer
        captured_path = []

        loop = QEventLoop()
        self.controller.photo_captured.connect(lambda p: (captured_path.append(p), loop.quit()))
        QTimer.singleShot(2500, loop.quit)

        result_path = self.controller.capture_photo()
        self.assertTrue(result_path)
        loop.exec()

        self.assertTrue(Path(result_path).exists())
        self.assertEqual(self.controller.get_last_captured_file(), result_path)

        # Clean up temporary captured file
        try:
            Path(result_path).unlink(missing_ok=True)
        except Exception:
            pass

    def test_video_recording_lifecycle(self):
        started_events = []
        stopped_events = []

        self.controller.video_started.connect(lambda p: started_events.append(p))
        self.controller.video_stopped.connect(lambda p: stopped_events.append(p))

        # Start recording
        vid_path = self.controller.start_video_recording()
        self.assertTrue(self.controller.is_recording())
        self.assertEqual(len(started_events), 1)

        # Stop recording
        final_path = self.controller.stop_video_recording()
        self.assertFalse(self.controller.is_recording())
        self.assertEqual(len(stopped_events), 1)
        self.assertTrue(Path(final_path).exists())

        # Clean up
        try:
            Path(final_path).unlink(missing_ok=True)
        except Exception:
            pass


class TestCameraWidgets(unittest.TestCase):
    """Tests Camera Viewfinder, TopBar, ControlsBar, and SettingsDialog widgets."""

    def setUp(self):
        self.cfg = CameraConfig()
        self.controller = CameraController(self.cfg)

    def test_viewfinder_overlays(self):
        vf = CameraViewfinder(self.controller)
        self.assertIsNotNone(vf.video_widget)
        self.assertIsNotNone(vf.grid_overlay)
        self.assertIsNotNone(vf.flash_overlay)

        # Grid toggle
        vf.set_grid_enabled(True)
        self.assertFalse(vf.grid_overlay.isHidden())
        vf.set_grid_enabled(False)
        self.assertTrue(vf.grid_overlay.isHidden())

        # Countdown HUD
        vf.show_countdown(3)
        self.assertFalse(vf.lbl_countdown.isHidden())
        self.assertEqual(vf.lbl_countdown.text(), "3")
        vf.show_countdown(0)
        self.assertTrue(vf.lbl_countdown.isHidden())

        # Recording Status
        vf.set_recording_status(True, 15)
        self.assertFalse(vf.rec_pill.isHidden())
        self.assertIn("00:15", vf.lbl_rec_status.text())
        vf.set_recording_status(False)
        self.assertTrue(vf.rec_pill.isHidden())

    def test_top_bar_controls(self):
        tb = CameraTopBar(self.cfg, self.controller)
        self.assertIsNotNone(tb.btn_device)
        self.assertIsNotNone(tb.btn_ratio)
        self.assertIsNotNone(tb.btn_timer)
        self.assertIsNotNone(tb.btn_grid)
        self.assertIsNotNone(tb.btn_settings)

        # Ratio toggle
        old_ratio = tb.btn_ratio.text()
        tb._on_cycle_ratio()
        self.assertNotEqual(tb.btn_ratio.text(), old_ratio)

        # Timer cycle
        tb._on_cycle_timer()
        self.assertIn(self.cfg.timer_seconds, (0, 3, 5, 10))

    def test_controls_bar_and_shutter_button(self):
        cb = CameraControlsBar(self.cfg, self.controller)
        self.assertIsNotNone(cb.btn_shutter)
        self.assertIsNotNone(cb.btn_mode_photo)
        self.assertIsNotNone(cb.btn_mode_video)

        # Mode switch
        cb._set_mode("video")
        self.assertEqual(self.cfg.mode, "video")
        self.assertEqual(cb.btn_shutter.mode, "video")

        cb._set_mode("photo")
        self.assertEqual(self.cfg.mode, "photo")
        self.assertEqual(cb.btn_shutter.mode, "photo")

    def test_camera_settings_dialog(self):
        dlg = CameraSettingsDialog(self.cfg, self.controller)
        self.assertIsInstance(dlg, QVitreDialog)
        self.assertIsNotNone(dlg.titlebar)
        self.assertTrue(any(w in dlg.windowTitle().lower() for w in ("camera", "kamera")))

        # Checkboxes and controls
        self.assertIsNotNone(dlg.chk_audio)
        self.assertIsNotNone(dlg.chk_sound)
        self.assertIsNotNone(dlg.chk_mirror)
        self.assertIsNotNone(dlg.chk_grid)
        self.assertIsNotNone(dlg.combo_mic)


class TestCameraWindowAndIntegration(unittest.TestCase):
    """Tests VitreCameraContentWidget, standalone window, and Shell system integration."""

    def test_camera_content_widget(self):
        cw = VitreCameraContentWidget()
        self.assertIsNotNone(cw)
        self.assertIsNotNone(cw.top_bar)
        self.assertIsNotNone(cw.viewfinder)
        self.assertIsNotNone(cw.controls_bar)

        # Retranslate without error
        cw.retranslate_ui()

    def test_create_camera_widget_factory(self):
        w = create_camera_widget()
        self.assertIsInstance(w, VitreCameraContentWidget)

    def test_standalone_window(self):
        win = VitreCameraWindow()
        self.assertIsNotNone(win)
        self.assertIsInstance(win.content_widget, VitreCameraContentWidget)

    def test_shell_integration(self):
        # 1. Single instance apps set
        self.assertIn("vitre-camera", SINGLE_INSTANCE_APPS)

        # 2. Vector icon helper
        cam_icon = SvgIconHelper.icon("camera", "#ffffff", 24)
        self.assertFalse(cam_icon.isNull())

        vitre_cam_icon = SvgIconHelper.icon("vitre-camera", "#ffffff", 24)
        self.assertFalse(vitre_cam_icon.isNull())

        # 3. Apps manager recognizes vitre-camera
        apps = apps_manager.get_all_apps()
        cam_app = next((a for a in apps if a.get("id") == "vitre-camera"), None)
        self.assertIsNotNone(cam_app)
        self.assertIn(cam_app.get("name"), ("Camera", "Kamera"))

        # 4. Desktop entry exists
        desktop_file = Path("config/xdg/vitre-camera.desktop")
        self.assertTrue(desktop_file.exists())
        content = desktop_file.read_text(encoding="utf-8")
        self.assertIn("Exec=vitre-camera", content)
        self.assertIn("Icon=camera", content)

    def test_video_sink_fallback_without_multimedia_widgets(self):
        from src.vitre_camera.widgets.viewfinder import VideoCanvasWidget
        canvas = VideoCanvasWidget()
        self.assertIsNotNone(canvas)
        self.assertEqual(canvas.styleSheet(), "background: #000000; border-radius: 12px;")


if __name__ == "__main__":
    unittest.main()
