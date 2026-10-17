"""
Test to verify that launching vitre-screcorder from desktop/app launcher
always opens the modern fixed top-center HUD bar (ScsaverHudBar)
and never the legacy container window.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.main import Desktop
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_screcorder.hud_bar import ScsaverHudBar
from src.vitre_screcorder.window import ScsaverMainWindow, ScsaverContentWidget


class TestScrecorderDesktopLaunch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.app.setApplicationName("Vitre Shell")
        cls.theme = Theme(config)
        cls.bridge = ServiceBridge(poll_ms=1000)
        cls.desktop = Desktop(cls.bridge, cls.theme)

    def _find_hud(self):
        # HUD may be topLevel Tool window or embedded child of Desktop (for deterministic top-center on Wayland)
        hud = next((w for w in QApplication.topLevelWidgets() if isinstance(w, ScsaverHudBar)), None)
        if hud is None:
            try:
                for w in self.desktop.findChildren(ScsaverHudBar):
                    if w.isVisible():
                        hud = w
                        break
                if hud is None:
                    for w in self.desktop.findChildren(ScsaverHudBar):
                        hud = w
                        break
            except Exception:
                pass
        return hud

    @classmethod
    def tearDownClass(cls):
        # Close any HUDs (both topLevel and embedded child)
        for w in list(QApplication.topLevelWidgets()):
            if isinstance(w, ScsaverHudBar):
                w._close_hud()
        try:
            for w in list(cls.desktop.findChildren(ScsaverHudBar)):
                w._close_hud()
        except Exception:
            pass
        cls.desktop.close()

    def tearDown(self):
        # Clean up any open HUDs
        for w in list(QApplication.topLevelWidgets()):
            if isinstance(w, ScsaverHudBar):
                w._close_hud()
        try:
            for w in list(self.desktop.findChildren(ScsaverHudBar)):
                w._close_hud()
        except Exception:
            pass

    def test_open_embedded_app_opens_hud_bar_not_legacy_window(self):
        """Verifies launch_app/open_embedded_app('vitre-screcorder') opens ScsaverHudBar."""
        initial_windows_count = len(self.desktop.window_manager.windows)

        res = self.desktop.open_embedded_app("vitre-screcorder")
        self.assertTrue(res)

        # Ensure NO new window was opened in window_manager
        self.assertEqual(
            len(self.desktop.window_manager.windows),
            initial_windows_count,
            "Legacy container window should NOT be added to window_manager"
        )

        # Verify ScsaverHudBar is created and visible (topLevel or embedded child)
        active_hud = self._find_hud()
        self.assertIsNotNone(active_hud, "ScsaverHudBar must be created")
        self.assertTrue(active_hud.isVisible(), "ScsaverHudBar must be visible")
        self.assertEqual(active_hud.mode, ScsaverHudBar.MODE_SCREENSHOT)

    def test_open_with_desktop_exec_arguments(self):
        """Verifies launch with %U or full desktop command opens HUD bar."""
        res = self.desktop.open_embedded_app("vitre-screcorder %U")
        self.assertTrue(res)

        active_hud = self._find_hud()
        self.assertIsNotNone(active_hud)
        self.assertTrue(active_hud.isVisible())

    def test_open_in_record_mode(self):
        """Verifies launching with record mode switches HUD to MODE_RECORD."""
        res = self.desktop.open_embedded_app("vitre-screcorder --mode record")
        self.assertTrue(res)

        active_hud = self._find_hud()
        self.assertIsNotNone(active_hud)
        self.assertTrue(active_hud.isVisible())
        self.assertEqual(active_hud.mode, ScsaverHudBar.MODE_RECORD)

    def test_close_hud_does_not_quit_shell_app(self):
        """Verifies _close_hud() closes the HUD without calling app.quit() on Vitre Shell."""
        self.desktop.open_embedded_app("vitre-screcorder")
        active_hud = self._find_hud()
        self.assertIsNotNone(active_hud)

        # Close the HUD
        active_hud._close_hud()

        # Application must still be valid and running
        self.assertIsNotNone(QApplication.instance())
        self.assertEqual(QApplication.instance().applicationName(), "Vitre Shell")

    def test_screenshot_image_file_opens_photos_not_screcorder(self):
        """Verifies opening a screenshot image path opens Photos, NOT Screen Recorder HUD."""
        # Clean any existing HUD
        self.tearDown()
        
        # Test command with 'screenshot' in the path
        test_path = "/home/user/Pictures/Screenshots/Screenshot_2026-09-23_220000.png"
        res = self.desktop.open_embedded_app(f"vitre-photos '{test_path}'")
        self.assertTrue(res)

        # ScsaverHudBar MUST NOT be opened or visible
        hud = self._find_hud()
        if hud:
            self.assertFalse(hud.isVisible(), "ScsaverHudBar must NOT be visible when opening an image")

        # Vitre Photos window MUST be in window_manager
        photos_windows = self.desktop.window_manager.get_windows_for_app("vitre-photos")
        self.assertGreater(len(photos_windows), 0, "vitre-photos window container must be created")

    def test_direct_image_path_opens_photos(self):
        """Verifies opening a direct image path (e.g. from file association) opens Photos."""
        self.tearDown()
        test_path = "C:/Users/test/Pictures/Screenshots/test_recorder_image.png"
        res = self.desktop.open_embedded_app(test_path)
        self.assertTrue(res)

        hud = self._find_hud()
        if hud:
            self.assertFalse(hud.isVisible(), "ScsaverHudBar must NOT be visible for direct image path")

        photos_windows = self.desktop.window_manager.get_windows_for_app("vitre-photos")
        self.assertGreater(len(photos_windows), 0, "vitre-photos window container must be created")

    def test_hud_area_selection_and_crop_video_recording(self):
        """Verifies cropping and recording a selected area in video mode."""
        from PySide6.QtCore import QRect
        from src.vitre_screcorder.recorder import recording_engine

        self.desktop.open_embedded_app("vitre-screcorder --mode record")
        hud = self._find_hud()
        self.assertIsNotNone(hud)
        self.assertTrue(hasattr(hud, "btn_rec_area"))

        # Test video area recording trigger
        test_rect = QRect(100, 100, 640, 480)
        hud._on_video_area_selected(test_rect)

        self.assertTrue(recording_engine.is_recording)
        self.assertTrue(hud.lbl_area_badge.isVisible())
        self.assertIn("640", hud.lbl_area_badge.text())

        # Test pause & resume
        hud._toggle_pause()
        self.assertTrue(recording_engine.is_paused)

        hud._toggle_pause()
        self.assertFalse(recording_engine.is_paused)

        # Stop recording
        hud._stop_recording()
        self.assertFalse(recording_engine.is_recording)

    def test_settings_popover_area_mode_and_delay(self):
        """Verifies settings popover controls area crop mode and delay."""
        from src.vitre_screcorder.hud_bar import ScRecorderSettingsPopover

        popover = ScRecorderSettingsPopover()
        self.assertFalse(popover.is_area_mode())
        self.assertEqual(popover.get_delay(), 0)

        # Switch to area crop mode
        popover.cmb_area.setCurrentIndex(1)
        self.assertTrue(popover.is_area_mode())

        # Set 3 second delay
        popover.cmb_delay.setCurrentIndex(1)
        self.assertEqual(popover.get_delay(), 3)
        popover.close()


if __name__ == "__main__":
    unittest.main()

