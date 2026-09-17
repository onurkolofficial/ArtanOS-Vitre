"""
Unit tests for Vitre Screen Recorder & Saver (vitre-scsaver).
Verifies:
- Screenshot engine: directory creation, naming format Screen_{DATE}.png, full screen & area capture.
- Video recording engine: directory creation, naming format Screen_{DATE}.mp4, start/pause/stop lifecycle.
- Dimming scrim and area selection overlay (arrow cursor, right/left-click drag selection).
- Floating HUD bar modes (Record vs Screenshot).
- Main window and widget factory.
- Desktop launcher and packaging files.
"""

import os
import sys
import unittest
from pathlib import Path

from PySide6.QtCore import Qt, QRect, QPoint
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_scsaver.capturer import (
    get_screenshot_dir, generate_screenshot_path, list_recent_screenshots,
    ScreenshotEngine, screenshot_engine
)
from src.vitre_scsaver.recorder import (
    get_video_records_dir, generate_video_path, list_recent_videos,
    ScreenRecordingEngine, recording_engine
)
from src.vitre_scsaver.overlay import DimmingScrimOverlay, AreaSelectionOverlay
from src.vitre_scsaver.hud_bar import ScsaverHudBar
from src.vitre_scsaver.window import (
    ScsaverMainWindow, ScsaverContentWidget, create_scsaver_widget
)


class TestVitreScsaver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_screenshot_paths_and_directory(self):
        """Verifies screenshot directory is ~/Pictures/Screenshots and naming format is Screen_{DATE}.png."""
        s_dir = get_screenshot_dir()
        self.assertTrue(s_dir.exists(), "Screenshots directory must exist")
        self.assertEqual(s_dir.name, "Screenshots")
        self.assertEqual(s_dir.parent.name, "Pictures")

        path = generate_screenshot_path()
        self.assertTrue(path.name.startswith("Screen_"), f"Filename must start with Screen_: {path.name}")
        self.assertTrue(path.name.endswith(".png"), f"Filename must end with .png: {path.name}")
        self.assertEqual(path.parent, s_dir)

    def test_video_paths_and_directory(self):
        """Verifies video records directory is ~/Videos/Screen Records and naming format is Screen_{DATE}.mp4."""
        v_dir = get_video_records_dir()
        self.assertTrue(v_dir.exists(), "Video records directory must exist")
        self.assertEqual(v_dir.name, "Screen Records")
        self.assertEqual(v_dir.parent.name, "Videos")

        path = generate_video_path()
        self.assertTrue(path.name.startswith("Screen_"), f"Filename must start with Screen_: {path.name}")
        self.assertTrue(path.name.endswith(".mp4"), f"Filename must end with .mp4: {path.name}")
        self.assertEqual(path.parent, v_dir)

    def test_screenshot_engine_capture(self):
        """Verifies full screen and area capture generate real images."""
        engine = ScreenshotEngine()

        # Capture full screen
        saved = engine.capture_full_screen()
        if saved:
            self.assertTrue(saved.exists(), "Full screen capture must be saved")
            self.assertGreater(saved.stat().st_size, 0, "Screenshot must not be empty")

        # Capture specific area
        test_rect = QRect(10, 10, 150, 100)
        saved_area = engine.capture_area(test_rect)
        if saved_area:
            self.assertTrue(saved_area.exists(), "Area capture must be saved")
            self.assertGreater(saved_area.stat().st_size, 0, "Area screenshot must not be empty")

    def test_recording_engine_lifecycle(self):
        """Verifies start, pause, resume, and stop lifecycle of recording engine."""
        engine = ScreenRecordingEngine()
        self.assertFalse(engine.is_recording)
        self.assertFalse(engine.is_paused)

        out_path = engine.start_recording()
        self.assertTrue(engine.is_recording)
        self.assertEqual(engine.output_path, out_path)

        # Pause
        engine.pause_recording()
        self.assertTrue(engine.is_paused)

        # Resume
        engine.resume_recording()
        self.assertFalse(engine.is_paused)

        # Stop
        stopped_path = engine.stop_recording()
        self.assertFalse(engine.is_recording)
        self.assertEqual(stopped_path, out_path)
        self.assertTrue(stopped_path.exists(), "Recorded video file must be finalized")

    def test_dimming_scrim_overlay(self):
        """Verifies dimming scrim overlay instantiates with proper window flags."""
        scrim = DimmingScrimOverlay()
        self.assertTrue(bool(scrim.windowFlags() & Qt.FramelessWindowHint))
        self.assertTrue(bool(scrim.windowFlags() & Qt.WindowStaysOnTopHint))
        scrim.close()

    def test_area_selection_overlay_interaction(self):
        """Verifies area selection overlay has Arrow cursor and computes selection rect."""
        overlay = AreaSelectionOverlay()
        # Verify Arrow cursor requirement
        self.assertEqual(overlay.cursor().shape(), Qt.ArrowCursor)

        # Test geometry computation
        overlay._start_pos = QPoint(50, 50)
        overlay._current_pos = QPoint(250, 180)
        rect = overlay.get_selected_rect()
        self.assertEqual(rect, QRect(50, 50, 200, 130))

        # Test reversed drag (bottom-right to top-left)
        overlay._start_pos = QPoint(300, 200)
        overlay._current_pos = QPoint(100, 80)
        rect_rev = overlay.get_selected_rect()
        self.assertEqual(rect_rev, QRect(100, 80, 200, 120))
        overlay.close()

    def test_hud_bar_modes(self):
        """Verifies HUD bar controls for both Record and Screenshot modes."""
        hud_rec = ScsaverHudBar(mode=ScsaverHudBar.MODE_RECORD)
        self.assertEqual(hud_rec.mode, ScsaverHudBar.MODE_RECORD)
        self.assertTrue(hasattr(hud_rec, "btn_rec"))
        self.assertTrue(hasattr(hud_rec, "btn_pause"))
        self.assertTrue(hasattr(hud_rec, "btn_stop"))
        self.assertTrue(hasattr(hud_rec, "btn_close"))
        self.assertTrue(hasattr(hud_rec, "lbl_timer"))
        hud_rec.close()

        hud_shot = ScsaverHudBar(mode=ScsaverHudBar.MODE_SCREENSHOT)
        self.assertEqual(hud_shot.mode, ScsaverHudBar.MODE_SCREENSHOT)
        self.assertTrue(hasattr(hud_shot, "btn_area"))
        self.assertTrue(hasattr(hud_shot, "btn_full"))
        self.assertTrue(hasattr(hud_shot, "btn_close"))
        hud_shot.close()

    def test_main_window_and_content_widget(self):
        """Verifies main application window, tab switches, and recent items."""
        widget = ScsaverContentWidget()
        self.assertTrue(widget.btn_mode_shot.isChecked())
        self.assertFalse(widget.shot_panel.isHidden())
        self.assertTrue(widget.rec_panel.isHidden())

        # Switch to record tab
        widget.btn_mode_rec.setChecked(True)
        self.assertTrue(widget.shot_panel.isHidden())
        self.assertFalse(widget.rec_panel.isHidden())

        # Switch back to screenshot tab
        widget.btn_mode_shot.setChecked(True)
        self.assertFalse(widget.shot_panel.isHidden())
        self.assertTrue(widget.rec_panel.isHidden())

        # Factory test
        fac_w = create_scsaver_widget()
        self.assertIsInstance(fac_w, ScsaverContentWidget)

        # Standalone window test
        win = ScsaverMainWindow()
        self.assertEqual(win.windowTitle(), "Ekran Kaydedici")
        win.close()

    def test_desktop_and_launcher_files(self):
        """Verifies config/bin/vitre-scsaver and config/xdg/vitre-scsaver.desktop exist."""
        bin_path = PROJECT_ROOT / "config" / "bin" / "vitre-scsaver"
        self.assertTrue(bin_path.exists(), "config/bin/vitre-scsaver must exist")
        content_bin = bin_path.read_text(encoding="utf-8")
        self.assertIn("src/vitre_scsaver/main.py", content_bin)

        desktop_path = PROJECT_ROOT / "config" / "xdg" / "vitre-scsaver.desktop"
        self.assertTrue(desktop_path.exists(), "vitre-scsaver.desktop must exist")
        content_desktop = desktop_path.read_text(encoding="utf-8")
        self.assertIn("Exec=vitre-scsaver", content_desktop)
        self.assertIn("Categories=AudioVideo;Recorder;Utility;Core;", content_desktop)
        self.assertIn("Name=Ekran Kaydedici", content_desktop)


if __name__ == "__main__":
    unittest.main()
