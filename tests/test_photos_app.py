"""Unit and integration tests for vitre-photos (Fotoğraflar)."""

import os
import sys
import unittest
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor, QPainter, QPixmap
from PySide6.QtCore import Qt, QRect, QPointF

# Ensure application runs in offscreen/test mode
os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_photos.backend.exif_reader import read_exif
from src.vitre_photos.backend.gallery_loader import GalleryLoader, SUPPORTED_EXTENSIONS
from src.vitre_photos.backend.image_engine import ImageEngine, MarkupItem
from src.vitre_photos.backend.recent_manager import RecentManager
from src.vitre_photos.backend.gif_player import GifPlayer
from src.vitre_photos.widgets.canvas import PhotoCanvas
from src.vitre_photos.widgets.toolbar import PhotosToolbar
from src.vitre_photos.widgets.filmstrip import FilmstripWidget
from src.vitre_photos.widgets.info_sidebar import InfoSidebar
from src.vitre_photos.widgets.edit_sidebar import EditSidebar
from src.vitre_photos.widgets.home_view import HomeView
from src.vitre_photos.widgets.gif_toolbar import GifToolbar
from src.vitre_photos.window import VitrePhotosWindow, PhotosContentWidget, create_photos_widget


class TestExifReader(unittest.TestCase):
    """Tests for pure-python zero-dependency EXIF reader."""

    def test_nonexistent_file(self):
        res = read_exif(Path("non_existent_file_xyz.jpg"))
        self.assertEqual(res, {})

    def test_empty_or_non_jpeg_file(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(b"NOT_A_JPEG_FILE")
            tf_path = Path(tf.name)
        try:
            res = read_exif(tf_path)
            self.assertEqual(res, {})
        finally:
            if tf_path.exists():
                tf_path.unlink()


class TestGalleryLoader(unittest.TestCase):
    """Tests for sibling gallery discovery and navigation."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = Path(self.temp_dir.name)

        # Create dummy image files and a non-image file
        (self.dir_path / "img_01.jpg").write_bytes(b"dummy")
        (self.dir_path / "img_02.png").write_bytes(b"dummy")
        (self.dir_path / "img_10.webp").write_bytes(b"dummy")
        (self.dir_path / "text.txt").write_bytes(b"dummy")
        (self.dir_path / "music.mp3").write_bytes(b"dummy")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_supported_extensions(self):
        self.assertIn(".png", SUPPORTED_EXTENSIONS)
        self.assertIn(".jpg", SUPPORTED_EXTENSIONS)
        self.assertIn(".jpeg", SUPPORTED_EXTENSIONS)
        self.assertIn(".webp", SUPPORTED_EXTENSIONS)
        self.assertIn(".bmp", SUPPORTED_EXTENSIONS)
        self.assertIn(".svg", SUPPORTED_EXTENSIONS)
        self.assertIn(".gif", SUPPORTED_EXTENSIONS)

    def test_scan_directory(self):
        loader = GalleryLoader()
        loader.load_path(self.dir_path)
        names = [p.name for p in loader.images]
        self.assertIn("img_01.jpg", names)
        self.assertIn("img_02.png", names)
        self.assertIn("img_10.webp", names)
        self.assertNotIn("text.txt", names)
        self.assertNotIn("music.mp3", names)
        self.assertEqual(len(loader.images), 3)

    def test_navigation_indices(self):
        loader = GalleryLoader()
        loader.load_path(self.dir_path / "img_01.jpg")
        self.assertEqual(loader.current_index, 0)
        self.assertEqual(loader.count, 3)

        # Test next navigation
        loader.next_image()
        self.assertEqual(loader.current_index, 1)
        self.assertEqual(loader.current_path.name, "img_02.png")

        # Test prev navigation
        loader.prev_image()
        self.assertEqual(loader.current_index, 0)
        self.assertEqual(loader.current_path.name, "img_01.jpg")


class TestImageEngine(unittest.TestCase):
    """Tests for ImageEngine transformations, adjustments, markups, and undo/redo."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

        # Create a test 100x80 image with colored quadrants
        img = QImage(100, 80, QImage.Format.Format_RGB32)
        img.fill(QColor(255, 0, 0))  # red
        painter = QPainter(img)
        painter.fillRect(50, 0, 50, 40, QColor(0, 255, 0))  # green top-right
        painter.fillRect(0, 40, 50, 40, QColor(0, 0, 255))  # blue bottom-left
        painter.fillRect(50, 40, 50, 40, QColor(255, 255, 255))  # white bottom-right
        painter.end()

        self.img_file = self.temp_path / "test_sample.png"
        img.save(str(self.img_file))

        self.engine = ImageEngine()
        self.assertTrue(self.engine.load_file(self.img_file))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initial_load(self):
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))
        self.assertFalse(self.engine.is_modified)

    def test_rotate_90(self):
        self.engine.rotate_90(clockwise=True)
        # Rotated 90°: dimensions become 80x100
        self.assertEqual((self.engine.width, self.engine.height), (80, 100))
        self.assertTrue(self.engine.is_modified)

        self.engine.undo()
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))

        self.engine.redo()
        self.assertEqual((self.engine.width, self.engine.height), (80, 100))

    def test_flip(self):
        self.engine.flip(horizontal=True)
        self.assertTrue(self.engine.is_modified)
        self.engine.undo()
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))

    def test_crop(self):
        # Crop 40x40 from (10, 10)
        self.engine.crop(QRect(10, 10, 40, 40))
        self.assertEqual((self.engine.width, self.engine.height), (40, 40))
        self.assertTrue(self.engine.is_modified)

        self.engine.undo()
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))

    def test_resize(self):
        self.engine.resize_image(200, 160, keep_aspect=False)
        self.assertEqual((self.engine.width, self.engine.height), (200, 160))
        self.assertTrue(self.engine.is_modified)

        self.engine.undo()
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))

    def test_adjustments_and_filters(self):
        # Apply brightness and saturation
        self.engine.set_adjustment("brightness", 20)
        self.engine.set_adjustment("contrast", 10)
        self.engine.set_adjustment("saturation", 15)
        self.assertIsNotNone(self.engine.display_pixmap)
        self.assertEqual((self.engine.width, self.engine.height), (100, 80))

        # Apply preset filter
        self.engine.set_filter("bw")
        self.assertIsNotNone(self.engine.display_pixmap)

        # Revert to original
        self.engine.revert_to_original()
        self.assertEqual(self.engine.adjustments["brightness"], 0)
        self.assertEqual(self.engine.adjustments["filter"], "none")

    def test_markup_items(self):
        item = MarkupItem(
            item_type="stroke",
            data={
                "color": "#ef4444",
                "width": 3,
                "points": [QPointF(10, 10), QPointF(20, 20), QPointF(30, 30)]
            }
        )
        self.engine.add_markup(item)
        self.assertEqual(len(self.engine.markups), 1)
        self.assertTrue(self.engine.is_modified)

        self.engine.undo()
        self.assertEqual(len(self.engine.markups), 0)

    def test_save_and_save_as(self):
        self.engine.rotate_90(clockwise=True)
        export_file = self.temp_path / "exported.png"
        success = self.engine.save(export_file)
        self.assertTrue(success)
        self.assertTrue(export_file.exists())

        # Verify saved image properties
        saved_img = QImage(str(export_file))
        self.assertEqual((saved_img.width(), saved_img.height()), (80, 100))


class TestRecentManager(unittest.TestCase):
    """Tests for RecentManager tracking and persistence."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        self.file1 = self.temp_path / "photo1.png"
        self.file1.write_bytes(b"dummy")
        self.file2 = self.temp_path / "photo2.jpg"
        self.file2.write_bytes(b"dummy")

        self.rm = RecentManager()
        # Point to temporary config file
        self.rm._config_dir = self.temp_path
        self.rm._recent_file = self.temp_path / "photos_recent.json"
        self.rm._items = []

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_get_recents(self):
        self.rm.add_recent(self.file1, 1920, 1080)
        self.rm.add_recent(self.file2, 800, 600)

        recents = self.rm.get_recents()
        self.assertEqual(len(recents), 2)
        # Most recent is file2
        self.assertEqual(recents[0]["name"], "photo2.jpg")
        self.assertEqual(recents[0]["width"], 800)
        self.assertEqual(recents[1]["name"], "photo1.png")

    def test_remove_recent(self):
        self.rm.add_recent(self.file1, 100, 100)
        self.rm.remove_recent(self.file1)
        self.assertEqual(len(self.rm.get_recents()), 0)

    def test_clear_recents(self):
        self.rm.add_recent(self.file1, 100, 100)
        self.rm.add_recent(self.file2, 200, 200)
        self.rm.clear_recents()
        self.assertEqual(len(self.rm.get_recents()), 0)


class TestGifPlayer(unittest.TestCase):
    """Tests for animated GIF player controls and state."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

        # 2-frame valid GIF89a
        gif_bytes = (
            b'GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00'
            b'!\xf9\x04\x00\x0a\x00\x00\x00'
            b',\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00'
            b'!\xf9\x04\x00\x0a\x00\x00\x00'
            b',\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02L\x01\x00'
            b';'
        )
        self.gif_file = self.temp_path / "animated.gif"
        self.gif_file.write_bytes(gif_bytes)

        self.player = GifPlayer()

    def tearDown(self):
        self.player.stop()
        self.temp_dir.cleanup()

    def test_load_animated_gif(self):
        loaded = self.player.load(self.gif_file)
        self.assertTrue(loaded)
        self.assertTrue(self.player.is_animated)
        self.assertGreaterEqual(self.player.total_frames, 2)

    def test_play_pause_and_step(self):
        self.player.load(self.gif_file)
        self.player.pause()
        self.assertFalse(self.player.is_playing)

        self.player.play()
        self.assertTrue(self.player.is_playing)

        # Step forward
        curr = self.player.current_frame
        self.player.step_forward()
        self.assertFalse(self.player.is_playing)

    def test_speed_adjustment(self):
        self.player.load(self.gif_file)
        self.player.set_speed(2.0)
        self.assertAlmostEqual(self.player.speed, 2.0)


class TestPhotoCanvas(unittest.TestCase):
    """Tests for Canvas zoom, pan, and crop overlay."""

    def setUp(self):
        self.canvas = PhotoCanvas()
        self.canvas.resize(600, 400)

        # Load dummy pixmap
        pm = QPixmap(200, 100)
        pm.fill(QColor(100, 150, 200))
        self.canvas.set_pixmap(pm)

    def test_zoom_fit_and_actual(self):
        self.canvas.zoom_to_fit()
        self.assertGreater(self.canvas.get_zoom(), 0.0)

        self.canvas.zoom_100()
        self.assertAlmostEqual(self.canvas.get_zoom(), 1.0)

    def test_zoom_in_out(self):
        self.canvas.zoom_100()
        initial_zoom = self.canvas.get_zoom()
        self.canvas.zoom_in()
        self.assertGreater(self.canvas.get_zoom(), initial_zoom)

        self.canvas.zoom_out()
        self.assertAlmostEqual(self.canvas.get_zoom(), initial_zoom, places=2)

    def test_crop_mode(self):
        self.canvas.set_mode(PhotoCanvas.MODE_CROP)
        self.assertEqual(self.canvas._mode, PhotoCanvas.MODE_CROP)
        crop_rect = self.canvas._crop_rect
        self.assertGreater(crop_rect.width(), 0)
        self.assertGreater(crop_rect.height(), 0)

        # Set 1:1 aspect ratio constraint
        self.canvas.set_crop_aspect_ratio(1.0)
        self.assertAlmostEqual(self.canvas._crop_rect.width(), self.canvas._crop_rect.height(), places=1)


class TestPhotosContentWidget(unittest.TestCase):
    """Tests for embedded PhotosContentWidget and factory function."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

        # Create test sample file
        img = QImage(120, 90, QImage.Format.Format_RGB32)
        img.fill(QColor(40, 120, 200))
        self.img_file = self.temp_path / "sample_widget_test.png"
        img.save(str(self.img_file))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_widget_without_file_opens_home(self):
        widget = create_photos_widget()
        self.assertEqual(widget.stack.currentIndex(), 0)
        widget.deleteLater()

    def test_create_widget_with_file_opens_viewer(self):
        widget = create_photos_widget(initial_path=self.img_file)
        self.assertEqual(widget.stack.currentIndex(), 1)
        self.assertIsNotNone(widget.current_path)
        self.assertEqual(widget.current_path.name, "sample_widget_test.png")

        # Test switching to home
        widget.show_home()
        self.assertEqual(widget.stack.currentIndex(), 0)
        widget.deleteLater()


class TestVitrePhotosWindow(unittest.TestCase):
    """Integration tests for the standalone application window."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

        # Create test sample file
        img = QImage(120, 90, QImage.Format.Format_RGB32)
        img.fill(QColor(40, 120, 200))
        self.img_file = self.temp_path / "sample_window_test.png"
        img.save(str(self.img_file))

        self.window = VitrePhotosWindow(initial_path=self.img_file)

    def tearDown(self):
        self.window.close()
        self.temp_dir.cleanup()

    def test_window_initialization(self):
        self.assertIsNotNone(self.window.current_path)
        self.assertEqual(self.window.current_path.name, "sample_window_test.png")
        self.assertTrue(
            "Photos" in self.window.windowTitle() or "Fotoğraflar" in self.window.windowTitle()
        )

    def test_toggle_sidebars(self):
        # Toggle info sidebar
        self.window.toggle_info_sidebar()
        self.assertFalse(self.window.info_sidebar.isHidden())
        self.window.toggle_info_sidebar()
        self.assertTrue(self.window.info_sidebar.isHidden())

        # Toggle edit sidebar
        self.window.toggle_edit_sidebar()
        self.assertFalse(self.window.edit_sidebar.isHidden())
        self.window.toggle_edit_sidebar()
        self.assertTrue(self.window.edit_sidebar.isHidden())

    def test_toolbar_actions(self):
        # Check toolbar widgets exist
        self.assertIsNotNone(self.window.toolbar.btn_home)
        self.assertIsNotNone(self.window.toolbar.btn_zoom_in)
        self.assertIsNotNone(self.window.toolbar.btn_zoom_out)
        self.assertIsNotNone(self.window.toolbar.btn_rotate_left)
        self.assertIsNotNone(self.window.toolbar.btn_rotate_right)
        self.assertIsNotNone(self.window.toolbar.btn_edit)
        self.assertIsNotNone(self.window.toolbar.btn_info)

    def test_retranslate_ui(self):
        self.window.retranslate_ui()
        self.assertIn(self.window.titlebar.title_label.text(), ["Photos", "Fotoğraflar"])

    def test_slideshow_controls(self):
        self.window.start_slideshow()
        self.assertTrue(self.window.is_slideshow_active)
        self.window.stop_slideshow()
        self.assertFalse(self.window.is_slideshow_active)


class TestPhotosFileDialogs(unittest.TestCase):
    """Tests ensuring system file dialog adaptation and no UnboundLocalError."""

    def test_home_view_open_file_no_unbound_local_error(self):
        from unittest.mock import patch
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog

        hv = HomeView()
        received_path = []
        hv.photo_opened.connect(lambda p: received_path.append(p))

        with patch.object(QVitreFileDialog, "getOpenFileName", return_value=("/mock/photo.png", "PNG Image (*.png)")) as mock_open:
            hv._on_open_file_clicked()
            mock_open.assert_called_once()
            self.assertEqual(len(received_path), 1)
            self.assertEqual(received_path[0], Path("/mock/photo.png"))

    def test_home_view_open_folder(self):
        from unittest.mock import patch
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog

        hv = HomeView()
        received_folder = []
        hv.folder_opened.connect(lambda p: received_folder.append(p))

        with patch.object(QVitreFileDialog, "getExistingDirectory", return_value="/mock/photos_dir") as mock_open:
            hv._on_open_folder_clicked()
            mock_open.assert_called_once()
            self.assertEqual(len(received_folder), 1)
            self.assertEqual(received_folder[0], Path("/mock/photos_dir"))

    def test_save_as_dialog_no_unbound_local_error(self):
        from unittest.mock import patch
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog

        cw = PhotosContentWidget()
        with tempfile.TemporaryDirectory() as td:
            src_img = Path(td) / "source.png"
            img = QImage(64, 64, QImage.Format_ARGB32)
            img.fill(QColor("#38bdf8"))
            img.save(str(src_img))
            cw.engine.load_file(src_img)

            target_save = Path(td) / "saved_output.png"
            with patch.object(QVitreFileDialog, "getSaveFileName", return_value=(str(target_save), "PNG Image (*.png)")) as mock_save:
                cw._on_save_as_clicked()
                mock_save.assert_called_once()
                self.assertTrue(target_save.exists())

    def test_vitre_file_dialog_init_with_file_path(self):
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(b"data")
            file_path = Path(tf.name)

        try:
            dlg = QVitreFileDialog(directory=str(file_path))
            self.assertEqual(dlg.current_dir, file_path.parent.resolve())
            self.assertEqual(dlg.fn_edit.text(), file_path.name)
            dlg.close()
        finally:
            if file_path.exists():
                file_path.unlink()


if __name__ == "__main__":
    unittest.main()
