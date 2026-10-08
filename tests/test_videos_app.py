"""
Unit and integration tests for vitre-videos (Videolar).
"""

import os
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

from PySide6.QtCore import Qt
from PySide6.QtMultimedia import QMediaPlayer

from src.vitre_videos.backend.playlist_loader import PlaylistLoader, SUPPORTED_VIDEO_EXTENSIONS
from src.vitre_videos.backend.recent_manager import RecentManager
from src.vitre_videos.backend.player_engine import PlayerEngine
from src.vitre_videos.widgets.home_view import HomeView
from src.vitre_videos.widgets.playback_bar import PlaybackBar
from src.vitre_videos.widgets.video_view import VideoView
from src.vitre_videos.widgets.playlist_sidebar import PlaylistSidebar
from src.vitre_videos.widgets.info_sidebar import InfoSidebar
from src.vitre_videos.window import VitreVideosWindow, VideosContentWidget, create_videos_widget
from src.vitre_shell.qvitre.dialog import QVitreFileDialog


class TestPlaylistLoader(unittest.TestCase):
    """Tests sibling video scanning and playlist navigation."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = Path(self.temp_dir.name)

        (self.dir_path / "vid_01.mp4").write_bytes(b"dummy")
        (self.dir_path / "vid_02.mkv").write_bytes(b"dummy")
        (self.dir_path / "vid_10.webm").write_bytes(b"dummy")
        (self.dir_path / "audio.mp3").write_bytes(b"dummy")
        (self.dir_path / "doc.txt").write_bytes(b"dummy")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_supported_extensions(self):
        self.assertIn(".mp4", SUPPORTED_VIDEO_EXTENSIONS)
        self.assertIn(".mkv", SUPPORTED_VIDEO_EXTENSIONS)
        self.assertIn(".avi", SUPPORTED_VIDEO_EXTENSIONS)
        self.assertIn(".webm", SUPPORTED_VIDEO_EXTENSIONS)
        self.assertIn(".mov", SUPPORTED_VIDEO_EXTENSIONS)

    def test_scan_directory(self):
        loader = PlaylistLoader()
        loader.load_path(self.dir_path)
        names = [p.name for p in loader.videos]
        self.assertIn("vid_01.mp4", names)
        self.assertIn("vid_02.mkv", names)
        self.assertIn("vid_10.webm", names)
        self.assertNotIn("audio.mp3", names)
        self.assertNotIn("doc.txt", names)
        self.assertEqual(loader.count, 3)

    def test_load_file_sets_index(self):
        loader = PlaylistLoader()
        target = self.dir_path / "vid_02.mkv"
        loader.load_path(target)
        self.assertEqual(loader.current_index, 1)
        self.assertEqual(loader.current_path.name, "vid_02.mkv")

        # Test next & prev
        next_vid = loader.next_video()
        self.assertEqual(next_vid.name, "vid_10.webm")
        self.assertEqual(loader.current_index, 2)

        prev_vid = loader.prev_video()
        self.assertEqual(prev_vid.name, "vid_02.mkv")
        self.assertEqual(loader.current_index, 1)


class TestRecentManager(unittest.TestCase):
    """Tests recent videos history persistence and operations."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.mgr = RecentManager()
        self.mgr.config_dir = Path(self.temp_dir.name)
        self.mgr.config_file = self.mgr.config_dir / "recent_videos.json"
        self.mgr._recents = []

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_get_recents(self):
        dummy_file = Path(self.temp_dir.name) / "movie.mp4"
        dummy_file.write_bytes(b"content")

        self.mgr.add_recent(dummy_file, position_ms=5000, duration_ms=60000)
        recents = self.mgr.get_recents()
        self.assertEqual(len(recents), 1)
        self.assertEqual(recents[0]["title"], "movie.mp4")
        self.assertEqual(recents[0]["last_position_ms"], 5000)
        self.assertEqual(recents[0]["duration_ms"], 60000)

        # Update position
        self.mgr.update_position(dummy_file, 12000)
        recents = self.mgr.get_recents()
        self.assertEqual(recents[0]["last_position_ms"], 12000)

        # Remove recent
        self.mgr.remove_recent(dummy_file)
        self.assertEqual(len(self.mgr.get_recents()), 0)


class TestPlayerEngine(unittest.TestCase):
    """Tests audio/video engine controls and properties."""

    def test_volume_controls(self):
        engine = PlayerEngine()
        engine.set_volume(75)
        self.assertEqual(engine.volume, 75)
        self.assertFalse(engine.is_muted)

        engine.toggle_mute()
        self.assertTrue(engine.is_muted)

        engine.toggle_mute()
        self.assertFalse(engine.is_muted)

    def test_speed_controls(self):
        engine = PlayerEngine()
        engine.set_speed(1.5)
        self.assertAlmostEqual(engine.speed, 1.5)

    def test_loop_mode(self):
        engine = PlayerEngine()
        self.assertEqual(engine.loop_mode, PlayerEngine.LOOP_OFF)
        engine.loop_mode = PlayerEngine.LOOP_ONE
        self.assertEqual(engine.loop_mode, PlayerEngine.LOOP_ONE)
        engine.loop_mode = PlayerEngine.LOOP_ALL
        self.assertEqual(engine.loop_mode, PlayerEngine.LOOP_ALL)


class TestHomeView(unittest.TestCase):
    """Tests HomeView cards, search, and file picker signals."""

    def test_home_view_init(self):
        hv = HomeView()
        self.assertIsNotNone(hv.btn_open_file)
        self.assertIsNotNone(hv.btn_open_folder)
        self.assertIsNotNone(hv.search_input)

    def test_open_file_dialog_no_unbound_local_error(self):
        hv = HomeView()
        received = []
        hv.video_opened.connect(lambda p: received.append(p))

        with patch.object(QVitreFileDialog, "getOpenFileName", return_value=("/mock/video.mp4", "MP4 Video (*.mp4)")) as mock_dlg:
            hv._on_open_file_clicked()
            mock_dlg.assert_called_once()
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0], Path("/mock/video.mp4"))

    def test_open_folder_dialog(self):
        hv = HomeView()
        received = []
        hv.folder_opened.connect(lambda p: received.append(p))

        with patch.object(QVitreFileDialog, "getExistingDirectory", return_value="/mock/videos_dir") as mock_dlg:
            hv._on_open_folder_clicked()
            mock_dlg.assert_called_once()
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0], Path("/mock/videos_dir"))


class TestVideosWindowAndContentWidget(unittest.TestCase):
    """Tests VideosContentWidget and VitreVideosWindow integration."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.sample_video = Path(self.temp_dir.name) / "sample.mp4"
        self.sample_video.write_bytes(b"dummy_video_stream")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_launch_shows_home_view(self):
        cw = VideosContentWidget(initial_path=None)
        # Stack 0 is HomeView
        self.assertEqual(cw.stack.currentIndex(), 0)

    def test_path_launch_starts_playback_view(self):
        cw = VideosContentWidget(initial_path=self.sample_video)
        # Stack 1 is Video Player View
        self.assertEqual(cw.stack.currentIndex(), 1)
        self.assertEqual(cw.engine.current_path, self.sample_video.resolve())

    def test_prompt_open_file_and_folder(self):
        cw = VideosContentWidget()
        with patch.object(QVitreFileDialog, "getOpenFileName", return_value=(str(self.sample_video), "MP4 Video (*.mp4)")):
            cw.prompt_open_file()
            self.assertEqual(cw.stack.currentIndex(), 1)

    def test_standalone_window(self):
        win = VitreVideosWindow(initial_path=None)
        self.assertTrue("Videos" in win.windowTitle() or "Videolar" in win.windowTitle())
        self.assertIsNotNone(win.content_widget)

        # Retranslate
        win.content_widget.retranslate_ui()

        # Factory function
        factory_widget = create_videos_widget(initial_path=None)
        self.assertIsInstance(factory_widget, VideosContentWidget)

    def test_video_error_overlay_handling(self):
        cw = VideosContentWidget(initial_path=self.sample_video)
        self.assertTrue(cw.video_view.error_overlay_wrap.isHidden())

        # Trigger playback error (such as moov atom not found / FormatError)
        cw._on_player_error("FormatError: moov atom not found")
        self.assertFalse(cw.video_view.error_overlay_wrap.isHidden())
        self.assertFalse(cw.video_view.error_card.lbl_detail.isHidden())
        self.assertIn("moov atom not found", cw.video_view.error_card.lbl_detail.text())

        # Clear error on new media
        cw.video_view.clear_error()
        self.assertTrue(cw.video_view.error_overlay_wrap.isHidden())


class TestPlaybackBar(unittest.TestCase):
    """Tests transport controls, seek bar, and icon definitions."""

    def test_backward_and_forward_vector_icons(self):
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        self.assertIn("backward", SvgIconHelper.SVGS)
        self.assertIn("forward", SvgIconHelper.SVGS)
        self.assertIn("skip_back", SvgIconHelper.SVGS)
        self.assertIn("skip_forward", SvgIconHelper.SVGS)

        # Vector rendering
        pm_back = SvgIconHelper.pixmap("backward", "#ffffff", 24)
        pm_fwd = SvgIconHelper.pixmap("forward", "#ffffff", 24)
        self.assertFalse(pm_back.isNull())
        self.assertFalse(pm_fwd.isNull())
        self.assertEqual(pm_back.width(), 24)
        self.assertEqual(pm_fwd.width(), 24)

        # Aliases
        self.assertEqual(SvgIconHelper.ALIASES.get("rewind"), "backward")
        self.assertEqual(SvgIconHelper.ALIASES.get("fast_forward"), "forward")

    def test_playback_bar_transport_buttons(self):
        bar = PlaybackBar()
        self.assertIsNotNone(bar.btn_prev)
        self.assertIsNotNone(bar.btn_step_back)
        self.assertIsNotNone(bar.btn_play)
        self.assertIsNotNone(bar.btn_step_fwd)
        self.assertIsNotNone(bar.btn_next)

        # Icons should be properly populated and not null
        self.assertFalse(bar.btn_prev.icon().isNull())
        self.assertFalse(bar.btn_step_back.icon().isNull())
        self.assertFalse(bar.btn_play.icon().isNull())
        self.assertFalse(bar.btn_step_fwd.icon().isNull())
        self.assertFalse(bar.btn_next.icon().isNull())


class TestDesktopVideosIntegration(unittest.TestCase):
    """Tests apps_manager and shell integration for vitre-videos."""

    def test_apps_manager_has_videos(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        app_entry = next((a for a in apps_manager._apps if a.get("id") == "vitre-videos"), None)
        self.assertIsNotNone(app_entry)
        self.assertEqual(app_entry["exec"], "vitre-videos")
        self.assertIn(app_entry["category_key"], ["AudioVideo", "Multimedia"])

    def test_open_embedded_app_opens_videos_widget(self):
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        bridge = ServiceBridge(poll_ms=1000)
        theme = Theme(config)
        desktop = Desktop(bridge, theme)

        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
            tf.write(b"sample")
            sample_mp4 = Path(tf.name)

        try:
            # 1. Direct video path
            res = desktop.open_embedded_app(str(sample_mp4))
            self.assertTrue(res)

            # 2. Command with vitre-videos
            res2 = desktop.open_embedded_app(f"vitre-videos {sample_mp4}")
            self.assertTrue(res2)
        finally:
            if sample_mp4.exists():
                sample_mp4.unlink()


if __name__ == "__main__":
    unittest.main()
