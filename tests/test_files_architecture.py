# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Files Clean Architecture Verification.
Verifies the new modular Vitre architecture:
- data/models (BookmarkItem serialization/deserialization)
- data/storage (BookmarksStorage atomic operations)
- core/constants (Enumerations, sizes, standards)
- core/services (FileInfo, FileSystemService, folder display names)
- core/operations (FileOperations, clipboard)
- layouts/ (FilesTabBar, PlacesSidebar, FilesToolbar, FilesGridView, FilesListView)
- views/ (FilesMainView, FilesSettingsView)
- window.py (VitreFilesWindow inheriting VitreWindow)
"""

import sys
import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import VitreWindow, VitreCard, VitreSegmentedControl, VitreBreadcrumbBar
from src.vitre_files.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION, ViewMode, SortField, SortOrder, IconSize
)
from src.vitre_files.core.services import (
    FileInfo, FileSystemService, get_standard_folder_display_name
)
from src.vitre_files.core.operations import (
    FileOperations, clipboard, ensure_default_user_folders
)
from src.vitre_files.data.models.bookmark import BookmarkItem
from src.vitre_files.data.storage.bookmarks_storage import BookmarksStorage
from src.vitre_files.layouts.tab_bar import FilesTabBar
from src.vitre_files.layouts.sidebar import PlacesSidebar
from src.vitre_files.layouts.toolbar import FilesToolbar
from src.vitre_files.views.main_view import FilesMainView, FilesContentWidget
from src.vitre_files.views.settings_view import FilesSettingsView
from src.vitre_files.window import VitreFilesWindow, create_files_widget


class TestFilesDataLayer(unittest.TestCase):
    """Tests data models and persistence storage."""

    def test_bookmark_model(self):
        item = BookmarkItem(id="bm_1", title="My Projects", icon_name="folder", path="/home/user/projects")
        self.assertEqual(item.id, "bm_1")
        self.assertEqual(item.title, "My Projects")

        d = item.to_dict()
        self.assertIsInstance(d, dict)
        self.assertEqual(d["path"], "/home/user/projects")

        restored = BookmarkItem.from_dict(d)
        self.assertEqual(restored.id, item.id)
        self.assertEqual(restored.title, item.title)
        self.assertEqual(restored.path, item.path)

    def test_bookmarks_storage_atomic_ops(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "bookmarks_test.json"
            storage = BookmarksStorage(file_path=file_path)

            self.assertEqual(storage.load(), [])

            items = [
                BookmarkItem(id="1", title="Docs", icon_name="file_text", path=str(Path(tmp_dir) / "docs")),
                BookmarkItem(id="2", title="Pictures", icon_name="image", path=str(Path(tmp_dir) / "pics")),
            ]
            storage.save(items)
            self.assertTrue(file_path.exists())

            loaded = storage.load()
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0].title, "Docs")
            self.assertEqual(loaded[1].title, "Pictures")

            storage.clear()
            self.assertEqual(storage.load(), [])


class TestFilesCoreServices(unittest.TestCase):
    """Tests core services and file system inspection."""

    def test_folder_display_name_translations(self):
        home = Path.home()
        from src.vitre_shell.core.i18n import _
        self.assertEqual(get_standard_folder_display_name(home), _("Home"))

    def test_file_info_metadata(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            test_file = Path(tmp_dir) / "sample.txt"
            test_file.write_text("Hello Vitre Files", encoding="utf-8")

            info = FileInfo(test_file)
            self.assertEqual(info.name, "sample.txt")
            self.assertFalse(info.is_dir)
            self.assertGreater(info.size_bytes, 0)
            self.assertIn("B", info.size_str)
            self.assertEqual(info.icon_name, "file_text")

    def test_file_system_service_navigation_and_sorting(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            td = Path(tmp_dir)
            (td / "b_folder").mkdir()
            (td / "a_file.txt").write_text("a", encoding="utf-8")
            (td / "c_file.txt").write_text("c", encoding="utf-8")

            service = FileSystemService(initial_path=td)
            self.assertEqual(service.current_path.resolve(), td.resolve())

            emitted_files = []
            service.files_updated.connect(emitted_files.append)
            service.refresh()

            self.assertTrue(len(emitted_files) > 0)
            files = emitted_files[-1]
            names = [f.name for f in files]
            self.assertIn("b_folder", names)
            self.assertIn("a_file.txt", names)
            self.assertIn("c_file.txt", names)

            # Folders first: b_folder should be at index 0
            self.assertEqual(files[0].name, "b_folder")


class TestFilesLayouts(unittest.TestCase):
    """Tests specialized layout components."""

    def test_toolbar_uses_vitre_breadcrumb(self):
        toolbar = FilesToolbar()
        self.assertIsInstance(toolbar.breadcrumb, VitreBreadcrumbBar)
        self.assertIsNotNone(toolbar.btn_more)

    def test_sidebar_and_tab_bar(self):
        sidebar = PlacesSidebar()
        self.assertIsNotNone(sidebar)

        tab_bar = FilesTabBar()
        self.assertEqual(len(tab_bar._tabs), 0)


class TestFilesViews(unittest.TestCase):
    """Tests FilesMainView, inline settings flipping, and settings view."""

    def setUp(self):
        self.view = FilesMainView()
        self.settings = self.view.settings_view

    def tearDown(self):
        self.settings._settings.set("appearance.theme_override", "system")
        self.view.deleteLater()

    def test_settings_view_components(self):
        self.assertIsInstance(self.settings.card_theme, VitreCard)
        self.assertIsInstance(self.settings.card_prefs, VitreCard)
        self.assertIsInstance(self.settings.card_about, VitreCard)
        self.assertIsInstance(self.settings.theme_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.view_switcher, VitreSegmentedControl)
        self.assertIsInstance(self.settings.size_switcher, VitreSegmentedControl)

    def test_inline_view_flipping(self):
        """FilesMainView swaps between file browsing and settings without popups."""
        self.assertFalse(self.view.is_settings_open())
        self.assertEqual(self.view.content_stack.currentWidget(), self.view.browser_page)

        # Show settings
        self.view.show_settings()
        self.assertTrue(self.view.is_settings_open())
        self.assertEqual(self.view.content_stack.currentWidget(), self.settings)

        # Back returns to browser
        self.settings.back_requested.emit()
        self.assertFalse(self.view.is_settings_open())
        self.assertEqual(self.view.content_stack.currentWidget(), self.view.browser_page)

        # Toggle settings
        self.view.toggle_settings()
        self.assertTrue(self.view.is_settings_open())
        self.view.toggle_settings()
        self.assertFalse(self.view.is_settings_open())

    def test_theme_override(self):
        self.settings.theme_switcher.set_current("dark")
        self.assertEqual(self.settings.get_theme_override(), "dark")
        self.settings.theme_switcher.set_current("light")
        self.assertEqual(self.settings.get_theme_override(), "light")
        self.settings.theme_switcher.set_current("system")
        self.assertEqual(self.settings.get_theme_override(), "system")


class TestFilesWindow(unittest.TestCase):
    """Tests VitreFilesWindow inheritance and embedding factory."""

    def test_window_inherits_vitre_window(self):
        win = VitreFilesWindow()
        self.assertIsInstance(win, VitreWindow)
        self.assertIsInstance(win.content_widget, FilesMainView)
        win.close()
        win.deleteLater()

    def test_create_files_widget_factory(self):
        widget = create_files_widget()
        self.assertIsInstance(widget, FilesMainView)
        self.assertIsInstance(widget, FilesContentWidget)
        widget.deleteLater()


if __name__ == "__main__":
    unittest.main()
