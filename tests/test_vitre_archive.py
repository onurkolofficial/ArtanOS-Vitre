from unittest.mock import patch, MagicMock
# -*- coding: utf-8 -*-
"""
Tests for Vitre Archive Manager - Vitre UI & Architecture Migration.
Verifies:
1. Architectural constants and application identification.
2. SVG icons rendering across all 3 icon themes (vitre-default, vitre-neon, vitre-pastel).
3. Data models and format detection.
4. Archive engine operations (create, list, extract, add, delete).
5. New Vitre UI dialogs (NewArchiveDialog, ArchiveProgressDialog, VitrePasswordDialog).
6. Application lifecycle (VitreArchiveApp) and main window (VitreArchiveWindow).
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    SvgIconHelper,
    VitreProgressBar,
    VitreProgressDialog,
    VitrePasswordDialog,
    VitreMessageBox,
)
from src.vitre_archive.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
)
from src.vitre_archive.core.models import (
    ArchiveEntry,
    ArchiveInfo,
    detect_format,
    is_archive_path,
    format_label,
    format_size,
    suggest_archive_name,
)
from src.vitre_archive.core.engine import (
    create_archive,
    list_archive,
    extract_archive,
    extract_entries,
    extract_single_entry,
    add_to_archive,
    delete_from_archive,
    is_archive_password_protected,
)
from src.vitre_archive.core.integration import (
    is_archive_file,
    quick_compress,
    quick_extract_here,
    quick_extract_to_folder,
    open_archive,
)
from src.vitre_archive.dialogs import (
    NewArchiveDialog,
    ArchiveProgressDialog,
    VitreArchiveMessageBox,
)
from src.vitre_archive.views.main_view import ArchiveMainView
from src.vitre_archive.window import VitreArchiveWindow, create_archive_widget
from src.vitre_archive.app import VitreArchiveApp


class TestVitreArchiveArchitecture(unittest.TestCase):
    """Verifies core constants, identifiers, and configuration."""

    def test_constants(self):
        self.assertEqual(APP_ID, "vitre-archive")
        self.assertEqual(APP_VERSION, "1.0.0.202611")
        self.assertGreaterEqual(DEFAULT_WIDTH, 700)
        self.assertGreaterEqual(DEFAULT_HEIGHT, 440)


class TestArchiveIconThemes(unittest.TestCase):
    """Verifies archive_manager vector icons across the 3 Artan OS icon themes."""

    def setUp(self):
        self._orig_theme = SvgIconHelper.get_theme()

    def tearDown(self):
        SvgIconHelper.set_theme(self._orig_theme)

    def test_vitre_default_icon(self):
        SvgIconHelper.set_theme("vitre-default")
        self.assertEqual(SvgIconHelper.get_theme_color("archive_manager"), "#f59e0b")
        icon = SvgIconHelper.get_icon("archive_manager", size=24)
        pix = icon.pixmap(24, 24)
        self.assertFalse(pix.isNull())
        self.assertEqual(pix.width(), 24)

    def test_vitre_neon_icon(self):
        SvgIconHelper.set_theme("vitre-neon")
        self.assertEqual(SvgIconHelper.get_theme_color("archive_manager"), "#fee440")
        icon = SvgIconHelper.get_icon("archive_manager", size=24)
        pix = icon.pixmap(24, 24)
        self.assertFalse(pix.isNull())
        self.assertEqual(pix.width(), 24)

    def test_vitre_pastel_icon(self):
        SvgIconHelper.set_theme("vitre-pastel")
        self.assertEqual(SvgIconHelper.get_theme_color("archive_manager"), "#fdba74")
        icon = SvgIconHelper.get_icon("archive_manager", size=24)
        pix = icon.pixmap(24, 24)
        self.assertFalse(pix.isNull())
        self.assertEqual(pix.width(), 24)

    def test_aliases_resolution(self):
        for alias in ("archive", "vitre-archive", "archive-manager", "file-roller"):
            icon = SvgIconHelper.get_icon(alias, size=16)
            pix = icon.pixmap(16, 16)
            self.assertFalse(pix.isNull(), f"Alias {alias} failed to render")


class TestArchiveModelsAndDetection(unittest.TestCase):
    """Verifies format detection, size formatting, and data structures."""

    def test_detect_format(self):
        self.assertEqual(detect_format("file.zip"), "zip")
        self.assertEqual(detect_format("backup.tar.gz"), "tar.gz")
        self.assertEqual(detect_format("backup.tar.xz"), "tar.xz")
        self.assertEqual(detect_format("backup.tar.bz2"), "tar.bz2")
        self.assertEqual(detect_format("archive.7z"), "7z")
        self.assertEqual(detect_format("image.iso"), "iso")
        self.assertIsNone(detect_format("notes.txt"))

    def test_is_archive_path(self):
        self.assertTrue(is_archive_path("test.zip"))
        self.assertTrue(is_archive_path("test.tar.gz"))
        self.assertTrue(is_archive_path("test.7z"))
        self.assertFalse(is_archive_path("document.pdf"))

    def test_format_size(self):
        self.assertEqual(format_size(500), "500 B")
        self.assertEqual(format_size(2048), "2.0 KB")
        self.assertEqual(format_size(1048576 * 5), "5.0 MB")

    def test_entry_ratio(self):
        e = ArchiveEntry(name="doc.txt", size=1000, compressed_size=400)
        self.assertAlmostEqual(e.ratio, 0.6)


class TestArchiveEngineOperations(unittest.TestCase):
    """Verifies create, list, extract, add, and delete archive operations."""

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.td = Path(self._temp_dir.name)
        # Create test sample files
        self.f1 = self.td / "sample1.txt"
        self.f1.write_text("Hello Vitre Archive 1", encoding="utf-8")
        self.f2 = self.td / "sample2.txt"
        self.f2.write_text("Hello Vitre Archive 2 - Longer Content for Compression", encoding="utf-8")

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_create_and_list_zip(self):
        arc = self.td / "test.zip"
        create_archive(arc, [self.f1, self.f2], fmt="zip")
        self.assertTrue(arc.exists())

        info = list_archive(arc)
        self.assertEqual(info.format, "zip")
        self.assertEqual(len(info.entries), 2)
        entry_names = [e.name for e in info.entries]
        self.assertIn("sample1.txt", entry_names)
        self.assertIn("sample2.txt", entry_names)

    def test_extract_archive(self):
        arc = self.td / "test_extract.zip"
        create_archive(arc, [self.f1, self.f2], fmt="zip")

        out_dir = self.td / "extracted"
        extract_archive(arc, out_dir)
        self.assertTrue((out_dir / "sample1.txt").exists())
        self.assertEqual((out_dir / "sample1.txt").read_text(encoding="utf-8"), "Hello Vitre Archive 1")

    def test_extract_entries_and_single(self):
        arc = self.td / "test_partial.zip"
        create_archive(arc, [self.f1, self.f2], fmt="zip")

        part_dir = self.td / "partial"
        extract_entries(arc, ["sample1.txt"], part_dir)
        self.assertTrue((part_dir / "sample1.txt").exists())
        self.assertFalse((part_dir / "sample2.txt").exists())

        prev_dir = self.td / "preview"
        single_path = extract_single_entry(arc, "sample2.txt", prev_dir)
        self.assertTrue(single_path.exists())
        self.assertEqual(single_path.name, "sample2.txt")

    def test_add_and_delete_from_archive(self):
        arc = self.td / "test_modify.zip"
        create_archive(arc, [self.f1], fmt="zip")
        info = list_archive(arc)
        self.assertEqual(len(info.entries), 1)

        # Add f2
        add_to_archive(arc, [self.f2], fmt="zip")
        info = list_archive(arc)
        self.assertEqual(len(info.entries), 2)

        # Delete f1
        delete_from_archive(arc, ["sample1.txt"], fmt="zip")
        info = list_archive(arc)
        self.assertEqual(len(info.entries), 1)
        self.assertEqual(info.entries[0].name, "sample2.txt")


class TestVitreArchiveUI(unittest.TestCase):
    """Verifies VitreArchiveWindow, ArchiveMainView, and Vitre dialogs."""

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.td = Path(self._temp_dir.name)
        self.f1 = self.td / "doc.txt"
        self.f1.write_text("Vitre UI Test", encoding="utf-8")
        self.arc = self.td / "demo.zip"
        create_archive(self.arc, [self.f1], fmt="zip")

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_archive_main_view(self):
        view = ArchiveMainView(initial_archive=self.arc)
        if view._worker:
            view._worker.wait(2000)
            app.processEvents()
        self.assertIsNotNone(view.table)
        self.assertIsNotNone(view.search)
        self.assertIsNotNone(view.progress)
        self.assertIsNotNone(view.fmt_badge)

    def test_archive_window_instantiation(self):
        win = VitreArchiveWindow(initial_archive=self.arc)
        self.assertEqual(win.app_id, APP_ID)
        self.assertIsInstance(win.main_view, ArchiveMainView)
        if win.main_view._worker:
            win.main_view._worker.wait(2000)
            app.processEvents()
        self.assertIn("demo.zip", win.main_view._title_text())

    def test_create_archive_widget_factory(self):
        widget = create_archive_widget(initial_archive=self.arc)
        if widget._worker:
            widget._worker.wait(2000)
            app.processEvents()
        self.assertIsInstance(widget, ArchiveMainView)

    def test_new_archive_dialog(self):
        dlg = NewArchiveDialog([self.f1])
        name, fmt, level, pwd = dlg.values()
        self.assertTrue(name.endswith(".zip"))
        self.assertEqual(fmt, "zip")
        self.assertIsNone(pwd)

    def test_archive_progress_dialog(self):
        dlg = ArchiveProgressDialog(title="Testing...", action_text="Working...")
        self.assertIn("Testing", dlg.windowTitle())
        dlg.update_progress(5, 10, "doc.txt")
        self.assertEqual(dlg.progress_bar.value(), 5)


class TestVitreArchiveAppLifecycle(unittest.TestCase):
    """Verifies VitreArchiveApp lifecycle, CLI execution, and window factory."""

    def test_app_creation(self):
        archive_app = VitreArchiveApp()
        self.assertEqual(archive_app.app_id, APP_ID)
        self.assertFalse(archive_app.single_instance_enabled)

    def test_cli_parsing_no_unbound_local(self):
        archive_app = VitreArchiveApp()
        # Ensure parsing args with i18n _ does not raise UnboundLocalError
        res = archive_app.run(["--extract-here", "non_existent_file.zip"])
        # Should return 1 on non-existent archive error, but not crash with UnboundLocalError
        self.assertIn(res, (0, 1))

    def test_create_main_window_lifecycle(self):
        archive_app = VitreArchiveApp()
        win = archive_app.create_main_window()
        self.assertIsInstance(win, VitreArchiveWindow)


class TestArchiveIntegration(unittest.TestCase):
    """Verifies core.integration helpers used by file manager and desktop shortcuts."""

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.td = Path(self._temp_dir.name)
        self.f1 = self.td / "sample_int.txt"
        self.f1.write_text("Integration content", encoding="utf-8")

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_is_archive_file(self):
        self.assertTrue(is_archive_file("demo.zip"))
        self.assertTrue(is_archive_file("demo.tar.gz"))
        self.assertFalse(is_archive_file("demo.txt"))

    def test_quick_compress_and_extract_here(self):
        arc = quick_compress([self.f1], fmt="zip")
        self.assertIsNotNone(arc)
        self.assertTrue(arc.exists())

        # Extract here
        out = quick_extract_here(arc)
        self.assertIsNotNone(out)

    def test_quick_extract_to_folder(self):
        arc = quick_compress([self.f1], fmt="zip")
        folder = quick_extract_to_folder(arc)
        self.assertIsNotNone(folder)
        self.assertTrue(folder.is_dir())
        self.assertTrue((folder / "sample_int.txt").exists())




class TestArchiveFileDialogs(unittest.TestCase):
    """Verifies that ArchiveMainView strictly uses Vitre UI VitreFileDialog and VitreSystemDialogs."""

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.td = Path(self._temp_dir.name)
        self.view = ArchiveMainView()

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_no_qfiledialog_in_archive_views(self):
        """Ensure QFileDialog is completely eliminated from main_view module."""
        import src.vitre_archive.views.main_view as mv_mod
        self.assertNotIn("QFileDialog", dir(mv_mod))
        self.assertTrue(hasattr(mv_mod, "VitreFileDialog"))
        self.assertTrue(hasattr(mv_mod, "VitreSystemDialogs"))

    @patch("src.vitre_archive.views.main_view.VitreFileDialog.getOpenFileName")
    def test_on_open_clicked_uses_vitre_file_dialog(self, mock_get_open):
        mock_get_open.return_value = (str(self.td / "sample.zip"), "*.zip")
        with patch.object(self.view, "open_archive") as mock_open_arc:
            self.view._on_open_clicked()
            mock_get_open.assert_called_once()
            args, kwargs = mock_get_open.call_args
            self.assertEqual(kwargs.get("parent"), self.view)
            mock_open_arc.assert_called_once_with(self.td / "sample.zip")

    @patch("src.vitre_archive.views.main_view.VitreFileDialog.getSaveFileName")
    @patch("src.vitre_archive.views.main_view.NewArchiveDialog.exec")
    @patch("src.vitre_archive.views.main_view.NewArchiveDialog.values")
    @patch("src.vitre_archive.views.main_view.create_archive")
    def test_on_new_clicked_uses_vitre_file_dialog(self, mock_create, mock_vals, mock_exec, mock_save):
        mock_exec.return_value = NewArchiveDialog.DialogCode.Accepted
        mock_vals.return_value = ("test.zip", "zip", 6, None)
        mock_save.return_value = (str(self.td / "new_archive.zip"), "*")

        with patch.object(self.view, "_run") as mock_run:
            self.view._on_new_clicked()
            mock_save.assert_called_once()
            args, kwargs = mock_save.call_args
            self.assertEqual(kwargs.get("parent"), self.view)
            mock_run.assert_called_once()

    @patch("src.vitre_archive.views.main_view.VitreFileDialog.getOpenFileNames")
    def test_on_add_clicked_uses_vitre_file_dialog(self, mock_get_names):
        mock_get_names.return_value = ([str(self.td / "a.txt"), str(self.td / "b.txt")], "*")
        self.view._info = MagicMock()
        self.view._info.path = self.td / "test.zip"

        with patch.object(self.view, "_run") as mock_run:
            self.view._on_add_clicked()
            mock_get_names.assert_called_once()
            args, kwargs = mock_get_names.call_args
            self.assertEqual(kwargs.get("parent"), self.view)
            mock_run.assert_called_once()

    @patch("src.vitre_archive.views.main_view.VitreFileDialog.getExistingDirectory")
    def test_on_extract_to_clicked_uses_vitre_file_dialog(self, mock_get_dir):
        dest = str(self.td / "extracted")
        mock_get_dir.return_value = dest
        self.view._info = MagicMock()
        self.view._info.path = self.td / "demo.zip"

        with patch.object(self.view, "_do_extract") as mock_extract:
            self.view._on_extract_to_clicked()
            mock_get_dir.assert_called_once()
            args, kwargs = mock_get_dir.call_args
            self.assertEqual(kwargs.get("parent"), self.view)
            mock_extract.assert_called_once_with(Path(dest))

    def test_vitre_file_dialog_multi_select_mode(self):
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        from PySide6.QtWidgets import QAbstractItemView
        dlg = VitreFileDialog(multiple_files=True)
        self.assertEqual(dlg.file_list.selectionMode(), QAbstractItemView.SelectionMode.ExtendedSelection)

    def test_vitre_system_dialogs_open_files_delegation(self):
        from src.vitre_ui import VitreSystemDialogs
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        with patch.object(VitreFileDialog, "getOpenFileNames", return_value=(["/file.txt"], "*")) as mock_fn:
            result = VitreSystemDialogs.open_files(title="Select")
            self.assertEqual(result, (["/file.txt"], "*"))
            mock_fn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
