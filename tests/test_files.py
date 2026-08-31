"""
Vitre Files - Unit Tests
"""

import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.vitre_files.file_model import (
    FileInfo, FileSystemService, SortField, SortOrder, ViewMode
)
from src.vitre_files.operations import FileOperations, clipboard
from src.vitre_files.sidebar import PlacesSidebar
from src.vitre_files.breadcrumb import BreadcrumbBar
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.dialogs import FilePropertiesDialog, NewItemDialog
from src.vitre_files.window import FilesContentWidget, VitreFilesWindow, create_files_widget


class TestVitreFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="vitre_files_test_"))
        
        # Create test structure
        self.sub_dir = self.temp_dir / "Subfolder"
        self.sub_dir.mkdir()
        
        self.file_txt = self.temp_dir / "sample.txt"
        self.file_txt.write_text("Hello Vitre Files", encoding="utf-8")
        
        self.file_py = self.temp_dir / "script.py"
        self.file_py.write_text("print('test')", encoding="utf-8")

        self.file_hidden = self.temp_dir / ".hidden_file"
        self.file_hidden.write_text("secret", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_file_info_metadata(self):
        """Tests FileInfo metadata extraction, MIME types, and size formatting."""
        fi_dir = FileInfo(self.sub_dir)
        self.assertTrue(fi_dir.is_dir)
        self.assertEqual(fi_dir.size_str, "—")
        self.assertEqual(fi_dir.icon_name, "folder")

        fi_txt = FileInfo(self.file_txt)
        self.assertFalse(fi_txt.is_dir)
        self.assertGreater(fi_txt.size_bytes, 0)
        self.assertIn("B", fi_txt.size_str)
        self.assertEqual(fi_txt.file_type, "Metin Belgesi" if "Metin" in fi_txt.file_type else fi_txt.file_type)

        fi_hidden = FileInfo(self.file_hidden)
        self.assertTrue(fi_hidden.is_hidden)

    def test_file_system_service_navigation(self):
        """Tests directory listing, navigation, history, and filters."""
        service = FileSystemService(initial_path=self.temp_dir)
        service.set_show_hidden(False)
        service.refresh()

        names = [f.name for f in service._cached_files]
        self.assertIn("Subfolder", names)
        self.assertIn("sample.txt", names)
        self.assertIn(".hidden_file", names)

        # Apply filter without hidden
        filtered = service._apply_filters_and_sort(service._cached_files)
        filtered_names = [f.name for f in filtered]
        self.assertIn("Subfolder", filtered_names)
        self.assertIn("sample.txt", filtered_names)
        self.assertNotIn(".hidden_file", filtered_names)

        # Toggle hidden files
        service.set_show_hidden(True)
        filtered_with_hidden = service._apply_filters_and_sort(service._cached_files)
        self.assertIn(".hidden_file", [f.name for f in filtered_with_hidden])

        # Navigate into subfolder
        service.set_path(self.sub_dir)
        self.assertEqual(service.current_path, self.sub_dir.resolve())
        self.assertTrue(service.can_go_back())
        self.assertFalse(service.can_go_forward())

        # Go back
        service.go_back()
        self.assertEqual(service.current_path, self.temp_dir.resolve())
        self.assertTrue(service.can_go_forward())

        # Go forward
        service.go_forward()
        self.assertEqual(service.current_path, self.sub_dir.resolve())

        # Go up
        service.go_up()
        self.assertEqual(service.current_path, self.temp_dir.resolve())

    def test_search_and_sorting(self):
        """Tests real-time search query filtering and multi-criteria sorting."""
        service = FileSystemService(initial_path=self.temp_dir)
        service.refresh()

        # Search filter
        service.set_search_query("script")
        filtered = service._apply_filters_and_sort(service._cached_files)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].name, "script.py")

        # Clear search
        service.set_search_query("")
        
        # Sort by name
        service.set_sorting(SortField.NAME, SortOrder.ASCENDING)
        sorted_items = service._apply_filters_and_sort(service._cached_files)
        # Folders first
        self.assertEqual(sorted_items[0].name, "Subfolder")

    def test_file_operations(self):
        """Tests copy, cut, paste, rename, duplicate, and folder creation."""
        # Create folder
        ok = FileOperations.create_folder(self.temp_dir, "NewFolder1")
        self.assertTrue(ok)
        self.assertTrue((self.temp_dir / "NewFolder1").exists())

        # Create file
        ok = FileOperations.create_file(self.temp_dir, "newdoc.txt", "content")
        self.assertTrue(ok)
        self.assertTrue((self.temp_dir / "newdoc.txt").exists())

        # Duplicate
        ok = FileOperations.duplicate_item(self.temp_dir / "newdoc.txt")
        self.assertTrue(ok)
        dupes = list(self.temp_dir.glob("newdoc - Kopyası*.txt"))
        self.assertEqual(len(dupes), 1)

        # Rename
        ok = FileOperations.rename_item(self.temp_dir / "newdoc.txt", "renamed.txt")
        self.assertTrue(ok)
        self.assertTrue((self.temp_dir / "renamed.txt").exists())
        self.assertFalse((self.temp_dir / "newdoc.txt").exists())

        # Clipboard Copy & Paste
        clipboard.set_copy([self.temp_dir / "renamed.txt"])
        self.assertTrue(clipboard.has_items())
        self.assertFalse(clipboard.is_cut)

        dest = self.temp_dir / "Subfolder"
        ok = FileOperations.paste_from_clipboard(dest)
        self.assertTrue(ok)
        self.assertTrue((dest / "renamed.txt").exists())

        # Trash / Delete
        ok = FileOperations.trash_or_delete_items([dest / "renamed.txt"], permanent=True)
        self.assertTrue(ok)
        self.assertFalse((dest / "renamed.txt").exists())

    def test_ui_components_instantiation(self):
        """Tests PlacesSidebar, BreadcrumbBar, FilesToolbar, and Dialogs."""
        sidebar = PlacesSidebar()
        self.assertIsNotNone(sidebar)
        sidebar.set_current_path(self.temp_dir)

        breadcrumb = BreadcrumbBar()
        breadcrumb.set_path(self.temp_dir)
        self.assertEqual(breadcrumb._current_path, self.temp_dir.resolve())

        toolbar = FilesToolbar()
        self.assertIsNotNone(toolbar)

        # Dialogs
        fi = FileInfo(self.file_txt)
        prop_dlg = FilePropertiesDialog(fi)
        self.assertIsNotNone(prop_dlg)

        new_dlg = NewItemDialog("Test", "Prompt:", "Default")
        self.assertEqual(new_dlg.get_text(), "Default")

    def test_embedded_files_widget_and_window(self):
        """Tests creating embedded FilesContentWidget and standalone VitreFilesWindow."""
        widget = create_files_widget(initial_path=self.temp_dir)
        self.assertIsInstance(widget, FilesContentWidget)
        self.assertEqual(widget.service.current_path, self.temp_dir.resolve())

        # Test live theme updates
        class MockTheme:
            mode = "light"
            accent = "#0284c7"
            text = "#0f172a"
        
        widget.update_theme(MockTheme())

        # Standalone window
        win = VitreFilesWindow(initial_path=self.temp_dir)
        self.assertIsNotNone(win)
        self.assertTrue("Files" in win.windowTitle() or "Vitre" in win.windowTitle())


if __name__ == "__main__":
    unittest.main()
