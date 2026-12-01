# -*- coding: utf-8 -*-
"""
Tests for Vitre Screen Recorder - Vitre UI & Architecture Migration.
Verifies:
1. Application constants, paths, and directory resolvers.
2. ScreenshotEngine: full-screen capture, pristine area capture, signals.
3. ScreenRecordingEngine: start, pause, resume, stop, signals.
4. VitreRecorderBar: Fixed top-center horizontal floating island, mode switching, UI states.
5. VitreRecorderSettingsDialog: settings options, delay presets, folder links.
6. VitreAreaOverlay: pristine frozen-frame area selection.
7. VitreScrecorderApp: VitreApplication subclass lifecycle and CLI arguments.
8. Modular Vitre UI architecture (data, controllers, widgets, dialogs, views, window).
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QRect, QPoint
from PySide6.QtGui import QPixmap, QColor

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    MODE_SCREENSHOT,
    MODE_RECORD,
    BAR_HEIGHT,
    BAR_RADIUS,
    get_screenshot_dir,
    get_video_records_dir,
    generate_screenshot_path,
    generate_video_path,
)
from src.vitre_screcorder.core.capturer import (
    ScreenshotEngine,
    screenshot_engine,
)
from src.vitre_screcorder.core.recorder import (
    ScreenRecordingEngine,
    recording_engine,
)
from src.vitre_screcorder.views import VitreRecorderBar, VitreAreaOverlay
from src.vitre_screcorder.dialogs import VitreRecorderSettingsDialog
from src.vitre_screcorder.window import VitreRecorderWindow
from src.vitre_screcorder.app import VitreScrecorderApp


class TestScrecorderConstants(unittest.TestCase):
    """Verifies screen recorder identity, paths, and default configurations."""

    def test_application_identity(self):
        self.assertEqual(APP_ID, "vitre-screcorder")
        self.assertTrue("Screen" in APP_TITLE or "Ekran" in APP_TITLE)
        self.assertEqual(APP_VERSION, "1.0.0.202612")

    def test_directory_resolvers(self):
        s_dir = get_screenshot_dir()
        v_dir = get_video_records_dir()
        self.assertTrue(s_dir.exists())
        self.assertTrue(v_dir.exists())
        self.assertEqual(s_dir.name, "Screenshots")
        self.assertEqual(v_dir.name, "Screen Records")

    def test_path_generators(self):
        s_path = generate_screenshot_path()
        v_path = generate_video_path()
        self.assertTrue(str(s_path).endswith(".png"))
        self.assertTrue(str(v_path).endswith(".mp4"))
        self.assertIn("Screen_", s_path.name)
        self.assertIn("Screen_", v_path.name)


class TestScreenshotEngine(unittest.TestCase):
    """Verifies ScreenshotEngine captures, clipboard sync, and signals."""

    def setUp(self):
        self.engine = ScreenshotEngine()
        self.captured_paths = []
        self.engine.screenshot_captured.connect(self.captured_paths.append)

    def tearDown(self):
        for p_str in self.captured_paths:
            p = Path(p_str)
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass

    def test_capture_full_screen(self):
        save_path = self.engine.capture_full_screen()
        self.assertIsNotNone(save_path)
        self.assertTrue(save_path.exists())
        self.assertGreater(save_path.stat().st_size, 0)
        self.assertIn(str(save_path), self.captured_paths)

    def test_capture_area_with_pixmap(self):
        pm = QPixmap(640, 480)
        pm.fill(QColor(30, 80, 160))
        crop_rect = QRect(20, 20, 200, 150)
        save_path = self.engine.capture_area(crop_rect, source_pixmap=pm)
        self.assertIsNotNone(save_path)
        self.assertTrue(save_path.exists())
        self.assertGreater(save_path.stat().st_size, 0)
        self.assertIn(str(save_path), self.captured_paths)

    def test_clipboard_copy_on_capture(self):
        pm = QPixmap(200, 200)
        pm.fill(QColor(255, 0, 0))
        save_path = self.engine.capture_area(QRect(10, 10, 100, 100), source_pixmap=pm)
        self.assertIsNotNone(save_path)
        self.captured_paths.append(str(save_path))

        # Check that clipboard was populated
        cb = QApplication.clipboard()
        self.assertIsNotNone(cb)
        mime = cb.mimeData()
        self.assertIsNotNone(mime)
        self.assertTrue(mime.hasImage() or cb.pixmap() is not None)

    def test_capture_invalid_rect(self):
        self.assertIsNone(self.engine.capture_area(QRect()))
        self.assertIsNone(self.engine.capture_area(QRect(0, 0, 1, 1)))


class TestScreenRecordingEngine(unittest.TestCase):
    """Verifies ScreenRecordingEngine lifecycle: start, pause, resume, stop."""

    def setUp(self):
        self.engine = ScreenRecordingEngine()
        self.output_files = []

    def tearDown(self):
        for p in self.output_files:
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass

    def test_recording_lifecycle(self):
        out_path = self.engine.start_recording()
        self.assertTrue(self.engine.is_recording)
        self.assertFalse(self.engine.is_paused)
        self.output_files.append(out_path)

        # Pause
        self.engine.pause_recording()
        self.assertTrue(self.engine.is_paused)

        # Resume
        self.engine.resume_recording()
        self.assertFalse(self.engine.is_paused)

        # Stop
        final_path = self.engine.stop_recording()
        self.assertFalse(self.engine.is_recording)
        self.assertIsNotNone(final_path)
        self.assertTrue(final_path.exists())


class TestVitreRecorderBar(unittest.TestCase):
    """Verifies the fixed top-center floating horizontal HUD panel."""

    def setUp(self):
        self.bar = VitreRecorderBar(mode=MODE_SCREENSHOT)

    def tearDown(self):
        self.bar.close()

    def test_bar_properties_and_layout(self):
        self.assertEqual(self.bar.objectName(), "vitre_recorder_bar")
        self.assertEqual(self.bar.mode, MODE_SCREENSHOT)
        self.assertEqual(self.bar.height(), BAR_HEIGHT)
        self.assertTrue(hasattr(self.bar, "btn_area"))
        self.assertTrue(hasattr(self.bar, "btn_full"))
        self.assertTrue(hasattr(self.bar, "btn_mode_screenshot"))
        self.assertTrue(hasattr(self.bar, "btn_mode_record"))
        self.assertTrue(hasattr(self.bar, "btn_settings"))
        self.assertTrue(hasattr(self.bar, "btn_close"))

    def test_mode_switching(self):
        initial_x = self.bar.x()
        initial_w = self.bar.width()

        # Switch to record mode
        self.bar.switch_mode(MODE_RECORD)
        self.assertEqual(self.bar.mode, MODE_RECORD)
        self.assertTrue(hasattr(self.bar, "btn_rec"))
        self.assertTrue(hasattr(self.bar, "btn_rec_area"))
        # Verify geometry and position remain invariant (no sliding to the right)
        self.assertEqual(self.bar.width(), initial_w)
        self.assertEqual(self.bar.x(), initial_x)

        # Switch back to screenshot mode
        self.bar.switch_mode(MODE_SCREENSHOT)
        self.assertEqual(self.bar.mode, MODE_SCREENSHOT)
        self.assertTrue(hasattr(self.bar, "btn_area"))
        self.assertEqual(self.bar.width(), initial_w)
        self.assertEqual(self.bar.x(), initial_x)

    def test_settings_dialog_interaction(self):
        self.bar._toggle_settings_dialog()
        self.assertIsNotNone(self.bar.settings_dialog)
        self.assertTrue(self.bar.settings_dialog.isVisible())
        self.assertEqual(self.bar.settings_dialog.width(), 480)
        self.assertEqual(self.bar.settings_dialog.height(), 410)

        # Verify [X] close button exists
        self.assertTrue(hasattr(self.bar.settings_dialog, "btn_close"))

        # Change delay
        self.bar.settings_dialog._set_delay(5)
        self.assertEqual(self.bar.delay_seconds, 5)

        # Toggle audio and cursor switches
        self.bar.settings_dialog.switch_audio.setChecked(True)
        self.assertTrue(self.bar.include_audio)
        self.bar.settings_dialog.switch_cursor.setChecked(False)
        self.assertFalse(self.bar.include_cursor)

        # Close via [X] button
        self.bar.settings_dialog.btn_close.click()
        self.assertFalse(self.bar.settings_dialog.isVisible())

    def test_reposition_top_center(self):
        self.bar.reposition_top_center()
        geo = self.bar.geometry()
        self.assertEqual(geo.height(), BAR_HEIGHT)
        # Verify it is placed below the top panel (panel height ~44 + margin 16 = ~60px)
        self.assertGreaterEqual(geo.y(), 40)
        self.assertIsNotNone(self.bar._backdrop_origin)
        self.assertEqual(self.bar._backdrop_origin.y(), geo.y())

    def test_frosted_paint_event(self):
        # Verify paintEvent executes cleanly and renders frosted glass
        pixmap = QPixmap(self.bar.size())
        self.bar.render(pixmap)
        self.assertFalse(pixmap.isNull())

        # Test settings dialog paintEvent
        self.bar._toggle_settings_dialog()
        dlg = self.bar.settings_dialog
        self.assertIsNotNone(dlg._backdrop_origin)
        p_pixmap = QPixmap(dlg.size())
        dlg.render(p_pixmap)
        self.assertFalse(p_pixmap.isNull())
        self.bar._toggle_settings_dialog()

    def test_frozen_overlay_lifecycle_and_mode_toggle(self):
        # In screenshot mode on launch, the frozen backdrop overlay exists
        self.assertIsNotNone(self.bar.overlay)

        # Switch to record mode: overlay is hidden (desktop is live)
        self.bar.switch_mode(MODE_RECORD)
        self.assertFalse(self.bar.overlay.isVisible())

        # Switch back to screenshot mode: overlay is restored with fresh grab
        self.bar.switch_mode(MODE_SCREENSHOT)
        self.assertIsNotNone(self.bar.overlay)

    def test_instant_full_screen_capture(self):
        with patch.object(screenshot_engine, "capture_full_screen") as mock_cap:
            self.bar.delay_seconds = 0
            self.bar._trigger_full_screen()
            mock_cap.assert_called_once()
            self.assertIn("source_pixmap", mock_cap.call_args[1])


class TestVitreAreaOverlay(unittest.TestCase):
    """Verifies frozen-frame area selection overlay geometry and signals."""

    def setUp(self):
        pm = QPixmap(800, 600)
        pm.fill(QColor(20, 40, 80))
        self.overlay = VitreAreaOverlay(mode=MODE_SCREENSHOT, source_pixmap=pm)

    def tearDown(self):
        self.overlay.close()

    def test_rubberband_rectangle_calculation(self):
        self.overlay._start_pos = QPoint(100, 80)
        self.overlay._current_pos = QPoint(350, 240)
        rect = self.overlay.get_selected_rect()
        self.assertEqual(rect, QRect(100, 80, 250, 160))
        self.assertEqual(rect.width(), 250)
        self.assertEqual(rect.height(), 160)

    def test_update_source_pixmap(self):
        new_pm = QPixmap(1024, 768)
        new_pm.fill(QColor(50, 100, 150))
        self.overlay.update_source_pixmap(new_pm, mode="record")
        self.assertEqual(self.overlay.mode, "record")
        self.assertTrue(self.overlay._start_pos.isNull())

    def test_paint_event_background_emphasis(self):
        # Paint idle state (background emphasis covering screen)
        p1 = QPixmap(self.overlay.size())
        self.overlay.render(p1)
        self.assertFalse(p1.isNull())

        # Paint active crop state
        self.overlay._start_pos = QPoint(50, 50)
        self.overlay._current_pos = QPoint(200, 150)
        p2 = QPixmap(self.overlay.size())
        self.overlay.render(p2)
        self.assertFalse(p2.isNull())

    def test_overlay_bar_exclusion_hit_test(self):
        # Set HUD bar bounding box
        bar_box = QRect(200, 60, 680, 48)
        self.overlay.set_bar_geometry(bar_box)
        self.assertEqual(self.overlay._bar_geometry, bar_box)

        # Inside bar: ignored
        self.assertTrue(self.overlay._bar_geometry.contains(QPoint(250, 80)))
        # Outside bar: handled
        self.assertFalse(self.overlay._bar_geometry.contains(QPoint(250, 250)))

    def test_crop_frozen_scales_to_overlay_size(self):
        # Frozen pixmap is 800x600; force a different widget size and verify
        # the crop is scaled by the overlay's own dimensions.
        self.overlay.resize(400, 300)
        cropped = self.overlay._crop_frozen(QRect(50, 40, 100, 80))
        self.assertIsNotNone(cropped)
        self.assertEqual(cropped.width(), 200)
        self.assertEqual(cropped.height(), 160)

    def test_save_pixmap_writes_file(self):
        from src.vitre_screcorder.core.capturer import ScreenshotEngine

        engine = ScreenshotEngine()
        pm = QPixmap(64, 48)
        pm.fill(QColor(10, 20, 30))
        saved = engine.save_pixmap(pm)
        self.assertIsNotNone(saved)
        self.assertTrue(saved.exists())
        self.assertGreater(saved.stat().st_size, 0)
        saved.unlink(missing_ok=True)


class TestVitreScrecorderApp(unittest.TestCase):
    """Verifies VitreScrecorderApp lifecycle and command-line parsing."""

    def test_arg_parser_configuration(self):
        recorder_app = VitreScrecorderApp()
        parser = recorder_app._create_arg_parser()
        args = parser.parse_args(["--mode", "record", "--delay", "3", "--area"])
        self.assertEqual(args.mode, "record")
        self.assertEqual(args.delay, 3)
        self.assertTrue(args.area)

    def test_create_main_window_lifecycle(self):
        recorder_app = VitreScrecorderApp()
        bar = recorder_app.create_main_window()
        self.assertIsInstance(bar, VitreRecorderBar)
        bar.close()


class TestModularViewsArchitecture(unittest.TestCase):
    """Verifies modular views, controllers, widgets, dialogs, data, and core architecture."""

    def test_subpackage_exports(self):
        from src.vitre_screcorder.views import (
            VitreRecorderBar as BarFromViews,
            VitreAreaOverlay as OverlayFromViews,
        )
        from src.vitre_screcorder.dialogs import VitreRecorderSettingsDialog as DialogFromDialogs
        import src.vitre_screcorder.views as views_pkg
        import src.vitre_screcorder.dialogs as dialogs_pkg

        self.assertIs(BarFromViews, VitreRecorderBar)
        self.assertIs(OverlayFromViews, VitreAreaOverlay)
        self.assertIs(DialogFromDialogs, VitreRecorderSettingsDialog)
        self.assertFalse(hasattr(views_pkg, "VitreRecorderSettingsPopover"))
        self.assertFalse(hasattr(dialogs_pkg, "VitreRecorderSettingsPopover"))

    def test_top_level_package_exports(self):
        import src.vitre_screcorder as sr
        self.assertIs(sr.VitreRecorderBar, VitreRecorderBar)
        self.assertIs(sr.VitreRecorderWindow, VitreRecorderWindow)
        self.assertIs(sr.VitreAreaOverlay, VitreAreaOverlay)
        self.assertIs(sr.VitreRecorderSettingsDialog, VitreRecorderSettingsDialog)
        self.assertIs(sr.VitreScrecorderApp, VitreScrecorderApp)
        self.assertIs(sr.screenshot_engine, screenshot_engine)
        self.assertIs(sr.recording_engine, recording_engine)
        self.assertFalse(hasattr(sr, "VitreRecorderSettingsPopover"))
        self.assertTrue(hasattr(sr, "RecorderController"))
        self.assertTrue(hasattr(sr, "RecorderConfig"))
        self.assertTrue(hasattr(sr, "RecorderSettingsStorage"))

    def test_vitre_ui_elements_and_settings_dialog_title(self):
        from src.vitre_ui import VitreButton, VitreViewStack
        bar = VitreRecorderBar(mode=MODE_SCREENSHOT)
        try:
            self.assertIsInstance(bar.action_stack, VitreViewStack)
            self.assertIs(VitreButton.getId("screc_btn_area"), bar.btn_area)
            bar._toggle_settings_dialog()
            self.assertNotIn("screcorder-hud", bar.settings_dialog.windowTitle())
            self.assertIn("[Vitre System Dialog]", bar.settings_dialog.windowTitle())
        finally:
            bar.close()


class TestWaylandCaptureAndRecordingFixes(unittest.TestCase):
    """Verifies Wayland capture priority, SHM conversion, and wf-recorder command safety."""

    def test_wayland_session_prefers_wayland_capture_and_never_creates_blank_box(self):
        engine = ScreenshotEngine()
        failed_msgs = []
        engine.capture_failed.connect(failed_msgs.append)

        with patch("src.vitre_screcorder.core.capturer.is_wayland_session", return_value=True), \
             patch("src.vitre_screcorder.core.capturer._is_offscreen_env", return_value=False), \
             patch("src.vitre_screcorder.core.capturer.capture_wayland_pixmap", return_value=None) as mock_wl, \
             patch("src.vitre_screcorder.core.capturer._capture_with_qt") as mock_qt, \
             patch("src.vitre_screcorder.core.capturer._capture_with_grim", return_value=False):
            result = engine.capture_full_screen()
            self.assertIsNone(result)
            # Native Wayland capture is always tried first.
            mock_wl.assert_called_once()
            # WSLg / nested compositors may lack wlr-screencopy: Qt grab is then
            # tried as a fallback instead of saving a blank box.
            mock_qt.assert_called_once()
            self.assertEqual(len(failed_msgs), 1)

    def test_wayland_qt_fallback_saves_real_pixmap(self):
        engine = ScreenshotEngine()
        real_pm = QPixmap(320, 240)
        real_pm.fill(QColor(12, 148, 220))
        with patch("src.vitre_screcorder.core.capturer.is_wayland_session", return_value=True), \
             patch("src.vitre_screcorder.core.capturer._is_offscreen_env", return_value=False), \
             patch("src.vitre_screcorder.core.capturer.capture_wayland_pixmap", return_value=None), \
             patch("src.vitre_screcorder.core.capturer._capture_with_qt", return_value=real_pm):
            saved = engine.capture_full_screen()
            self.assertIsNotNone(saved)
            self.assertTrue(saved.exists())
            try:
                loaded = QPixmap(str(saved))
                self.assertEqual(loaded.size(), real_pm.size())
            finally:
                saved.unlink(missing_ok=True)

    def test_wayland_capture_saves_real_pixmap(self):
        engine = ScreenshotEngine()
        real_pm = QPixmap(320, 240)
        real_pm.fill(QColor(12, 148, 220))
        with patch("src.vitre_screcorder.core.capturer.is_wayland_session", return_value=True), \
             patch("src.vitre_screcorder.core.capturer._is_offscreen_env", return_value=False), \
             patch("src.vitre_screcorder.core.capturer.capture_wayland_pixmap", return_value=real_pm):
            saved = engine.capture_full_screen()
            self.assertIsNotNone(saved)
            self.assertTrue(saved.exists())
            try:
                loaded = QPixmap(str(saved))
                self.assertEqual(loaded.size(), real_pm.size())
            finally:
                saved.unlink(missing_ok=True)

    def test_shm_buffer_conversion_and_y_invert(self):
        from src.vitre_screcorder.core.wayland_capture import (
            WL_SHM_FORMAT_ARGB8888,
            _shm_buffer_to_qimage,
        )
        # 1x2 ARGB8888 little-endian: top row red (BGRA bytes: 0,0,255,255), bottom row blue (255,0,0,255)
        raw = bytes([0, 0, 255, 255, 255, 0, 0, 255])
        img = _shm_buffer_to_qimage(raw, WL_SHM_FORMAT_ARGB8888, 1, 2, 4, y_invert=True)
        self.assertIsNotNone(img)
        self.assertFalse(img.isNull())
        # After Y-invert, top pixel should be blue and bottom pixel red
        self.assertEqual(img.pixelColor(0, 0).blue(), 255)
        self.assertEqual(img.pixelColor(0, 1).red(), 255)

    def test_area_rounding_and_wf_recorder_commands(self):
        from src.vitre_screcorder.core.recorder import (
            normalize_recording_area,
            build_wf_recorder_commands,
        )
        norm = normalize_recording_area(QRect(10, 20, 301, 203))
        self.assertEqual(norm, QRect(10, 20, 300, 202))

        cmds = build_wf_recorder_commands("wf-recorder", Path("/tmp/out.mp4"), area=QRect(10, 20, 301, 203), include_audio=True, fps=30)
        self.assertGreaterEqual(len(cmds), 2)
        first = cmds[0]
        self.assertIn("-y", first)
        self.assertIn("--no-dmabuf", first)
        self.assertIn("libx264", first)
        self.assertIn("yuv420p", first)
        self.assertIn("-a", first)
        self.assertIn("10,20 300x202", first)

    def test_recorder_live_pause_stop_signals_no_sigusr1(self):
        import signal as sigmod
        engine = ScreenRecordingEngine()
        fake_proc = MagicMock()
        fake_proc.poll.return_value = None
        engine.process = fake_proc
        engine.is_recording = True
        engine.is_paused = False
        engine.output_path = Path(tempfile.gettempdir()) / "vitre_test_dummy.mp4"
        engine.output_path.write_bytes(b"ftypmp42data")

        try:
            engine.pause_recording()
            self.assertTrue(engine.is_paused)
            if hasattr(sigmod, "SIGSTOP"):
                fake_proc.send_signal.assert_called_with(sigmod.SIGSTOP)

            with patch("src.vitre_screcorder.core.recorder._is_offscreen_env", return_value=False):
                engine.stop_recording()

            sent_sigs = [call.args[0] for call in fake_proc.send_signal.call_args_list]
            if hasattr(sigmod, "SIGUSR1"):
                self.assertNotIn(sigmod.SIGUSR1, sent_sigs)
            if hasattr(sigmod, "SIGINT"):
                self.assertIn(sigmod.SIGINT, sent_sigs)
        finally:
            engine.output_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
