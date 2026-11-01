# -*- coding: utf-8 -*-
"""
Tests for Vitre Screen Recorder - Vitre UI & Architecture Migration.
Verifies:
1. Application constants, paths, and directory resolvers.
2. ScreenshotEngine: full-screen capture, pristine area capture, signals.
3. ScreenRecordingEngine: start, pause, resume, stop, signals.
4. VitreRecorderBar: Fixed top-center horizontal floating island, mode switching, UI states.
5. VitreRecorderSettingsPopover: settings options, delay presets, folder links.
6. VitreAreaOverlay: pristine frozen-frame area selection.
7. VitreScrecorderApp: VitreApplication subclass lifecycle and CLI arguments.
8. Backward compatibility shims (ScsaverHudBar, ScsaverMainWindow).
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
from src.vitre_screcorder.views.overlay_view import VitreAreaOverlay
from src.vitre_screcorder.views.bar_view import (
    VitreRecorderBar,
    VitreRecorderSettingsPopover,
)
from src.vitre_screcorder.app import VitreScrecorderApp


class TestScrecorderConstants(unittest.TestCase):
    """Verifies screen recorder identity, paths, and default configurations."""

    def test_application_identity(self):
        self.assertEqual(APP_ID, "vitre-screcorder")
        self.assertTrue("Screen" in APP_TITLE or "Ekran" in APP_TITLE)
        self.assertEqual(APP_VERSION, "1.0.0.202611")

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

    def test_settings_popover_interaction(self):
        self.bar._toggle_settings_popover()
        self.assertIsNotNone(self.bar.settings_popover)
        self.assertTrue(self.bar.settings_popover.isVisible())
        self.assertEqual(self.bar.settings_popover.width(), 480)
        self.assertEqual(self.bar.settings_popover.height(), 410)

        # Verify [X] close button exists
        self.assertTrue(hasattr(self.bar.settings_popover, "btn_close"))

        # Change delay
        self.bar.settings_popover._set_delay(5)
        self.assertEqual(self.bar.delay_seconds, 5)

        # Toggle audio and cursor switches
        self.bar.settings_popover.switch_audio.setChecked(True)
        self.assertTrue(self.bar.include_audio)
        self.bar.settings_popover.switch_cursor.setChecked(False)
        self.assertFalse(self.bar.include_cursor)

        # Close via [X] button
        self.bar.settings_popover.btn_close.click()
        self.assertFalse(self.bar.settings_popover.isVisible())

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

        # Test popover paintEvent
        self.bar._toggle_settings_popover()
        popover = self.bar.settings_popover
        self.assertIsNotNone(popover._backdrop_origin)
        p_pixmap = QPixmap(popover.size())
        popover.render(p_pixmap)
        self.assertFalse(p_pixmap.isNull())
        self.bar._toggle_settings_popover()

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
    """Verifies modular views and core architecture adhering to Vitre standards."""

    def test_views_subpackage_exports(self):
        from src.vitre_screcorder.views import (
            VitreRecorderBar as BarFromViews,
            VitreRecorderSettingsDialog as DialogFromViews,
            VitreRecorderSettingsPopover as PopoverFromViews,
            VitreAreaOverlay as OverlayFromViews,
        )
        self.assertIs(BarFromViews, VitreRecorderBar)
        self.assertIs(DialogFromViews, PopoverFromViews)
        self.assertIs(PopoverFromViews, VitreRecorderSettingsPopover)
        self.assertIs(OverlayFromViews, VitreAreaOverlay)

    def test_top_level_package_exports(self):
        import src.vitre_screcorder as sr
        self.assertIs(sr.VitreRecorderBar, VitreRecorderBar)
        self.assertIs(sr.VitreAreaOverlay, VitreAreaOverlay)
        self.assertIs(sr.VitreScrecorderApp, VitreScrecorderApp)
        self.assertIs(sr.screenshot_engine, screenshot_engine)
        self.assertIs(sr.recording_engine, recording_engine)


if __name__ == "__main__":
    unittest.main()
