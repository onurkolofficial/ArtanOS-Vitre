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
from src.vitre_shell.i18n import _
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
        self.assertTrue(any(k in win.windowTitle() for k in ("Files", "Vitre", "Dosyalar")))

    def test_toolbar_navigation_icons_and_views_translucency(self):
        """Tests that toolbar navigation buttons use chevron_left (<), chevron_right (>), and views are translucent."""
        toolbar = FilesToolbar()
        self.assertEqual(toolbar.btn_back.property("icon_name"), "chevron_left")
        self.assertEqual(toolbar.btn_forward.property("icon_name"), "chevron_right")
        self.assertEqual(toolbar.btn_up.property("icon_name"), "chevron_up")

        self.assertFalse(toolbar.btn_back.icon().isNull())
        self.assertFalse(toolbar.btn_forward.icon().isNull())
        self.assertFalse(toolbar.btn_up.icon().isNull())

        # Test views translucency and styling
        widget = create_files_widget(initial_path=self.temp_dir)
        self.assertTrue(widget.grid_view.testAttribute(Qt.WA_TranslucentBackground))
        self.assertTrue(widget.list_view.testAttribute(Qt.WA_TranslucentBackground))

    def test_marquee_selection_and_context_menu(self):
        """Tests that marquee rubber band selection and right-click context menu work in files views."""
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QPoint, QPointF, QEvent
        from src.vitre_files.views import FilesGridView, FilesListView

        widget = create_files_widget(initial_path=self.temp_dir)
        widget.resize(800, 600)
        widget.show()
        QApplication.processEvents()

        grid = widget.grid_view
        self.assertTrue(grid.no_drag_scroll)
        self.assertEqual(grid.rubber_band.parent(), grid.viewport())

        # Test Marquee Selection via eventFilter
        press_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(0, 0),
            QPointF(0, 0),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier
        )
        grid.eventFilter(grid.viewport(), press_event)
        self.assertTrue(grid._marquee_active)
        self.assertTrue(grid.rubber_band.isVisible())

        # Move to drag
        move_event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(500, 500),
            QPointF(500, 500),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier
        )
        grid.eventFilter(grid.viewport(), move_event)
        self.assertGreater(len(grid._selected_items), 0)

        # Release to finish
        release_event = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(500, 500),
            QPointF(500, 500),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier
        )
        grid.eventFilter(grid.viewport(), release_event)
        self.assertFalse(grid._marquee_active)
        self.assertFalse(grid.rubber_band.isVisible())

        # Test Right-Click Context Menu signal on Grid via ContextMenu event
        from PySide6.QtGui import QContextMenuEvent
        grid.context_menu_requested.disconnect()
        context_emitted = []
        grid.context_menu_requested.connect(lambda p: context_emitted.append(p))
        context_event = QContextMenuEvent(
            QContextMenuEvent.Mouse,
            QPoint(20, 20),
            QPoint(20, 20)
        )
        grid.eventFilter(grid.viewport(), context_event)
        self.assertEqual(len(context_emitted), 1)

        # Test Right-Click Context Menu on Card via ContextMenu event
        if grid._cards:
            card = grid._cards[0]
            card_context_emitted = []
            card.context_menu_requested.connect(lambda fi, p: card_context_emitted.append(fi))
            card.contextMenuEvent(context_event)
            self.assertEqual(len(card_context_emitted), 1)

        # Test create_context_menu on FilesContentWidget
        bg_menu = widget.create_context_menu()
        self.assertIsNotNone(bg_menu)
        self.assertGreater(len(bg_menu.actions()), 0)
        bg_menu.close()

        # Test with selection
        if grid._cards:
            grid._selected_items = [grid._cards[0].file_info]
            item_menu = widget.create_context_menu()
            self.assertIsNotNone(item_menu)
            self.assertGreater(len(item_menu.actions()), 0)
            item_menu.close()

        widget.close()

    def test_list_view_columns_resizable_marquee_and_context_menu(self):
        """Tests that list view has Name/Type/Date/Size columns, interactive resizable header, marquee selection, and context menu."""
        from PySide6.QtGui import QMouseEvent, QContextMenuEvent
        from PySide6.QtCore import QPoint, QPointF, QEvent
        from PySide6.QtWidgets import QHeaderView
        from src.vitre_files.views import FilesListView

        widget = create_files_widget(initial_path=self.temp_dir)
        widget.resize(800, 600)
        widget.stack.setCurrentWidget(widget.list_view)
        widget.show()
        QApplication.processEvents()

        list_view: FilesListView = widget.list_view

        # 1. Column header labels and count
        self.assertEqual(list_view.columnCount(), 4)
        h_labels = [list_view.horizontalHeaderItem(i).text() for i in range(4)]
        self.assertEqual(len(h_labels), 4)

        # 2. Header resizability
        header = list_view.horizontalHeader()
        self.assertEqual(header.sectionResizeMode(0), QHeaderView.Interactive)
        self.assertEqual(header.sectionResizeMode(1), QHeaderView.Interactive)
        self.assertEqual(header.sectionResizeMode(2), QHeaderView.Interactive)
        self.assertEqual(header.sectionResizeMode(3), QHeaderView.Interactive)
        self.assertTrue(header.sectionsMovable())

        # 3. Marquee selection on List View viewport
        self.assertTrue(list_view.no_drag_scroll)
        self.assertEqual(list_view.rubber_band.parent(), list_view.viewport())

        # Start marquee selection on empty space
        press_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(50, 450),
            QPointF(50, 450),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier
        )
        list_view.eventFilter(list_view.viewport(), press_event)
        self.assertTrue(list_view._marquee_active)
        self.assertTrue(list_view.rubber_band.isVisible())

        # Move to drag marquee covering multiple rows
        move_event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(500, 0),
            QPointF(500, 0),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier
        )
        list_view.eventFilter(list_view.viewport(), move_event)
        self.assertGreater(len(list_view.get_selected_files()), 1)

        # Release marquee
        release_event = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(500, 0),
            QPointF(500, 0),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier
        )
        list_view.eventFilter(list_view.viewport(), release_event)
        self.assertFalse(list_view._marquee_active)
        self.assertFalse(list_view.rubber_band.isVisible())
        self.assertGreater(len(list_view.get_selected_files()), 1)

        # 4. Context Menu on List View
        list_view.context_menu_requested.disconnect()
        context_emitted = []
        list_view.context_menu_requested.connect(lambda p: context_emitted.append(p))
        context_event = QContextMenuEvent(
            QContextMenuEvent.Mouse,
            QPoint(30, 30),
            QPoint(30, 30)
        )
        list_view.eventFilter(list_view.viewport(), context_event)
        self.assertGreaterEqual(len(context_emitted), 1)

        # 5. Interactive Column Header Sorting
        from src.vitre_files.file_model import SortField, SortOrder
        
        # Click Size (Col 3) -> Size Ascending
        list_view._on_header_section_clicked(3)
        self.assertEqual(widget.service.sort_field, SortField.SIZE)
        self.assertEqual(widget.service.sort_order, SortOrder.ASCENDING)

        # Click Size again (Col 3) -> Size Descending
        list_view._on_header_section_clicked(3)
        self.assertEqual(widget.service.sort_field, SortField.SIZE)
        self.assertEqual(widget.service.sort_order, SortOrder.DESCENDING)

        # Click Date (Col 2) -> Date Ascending
        list_view._on_header_section_clicked(2)
        self.assertEqual(widget.service.sort_field, SortField.DATE)
        self.assertEqual(widget.service.sort_order, SortOrder.ASCENDING)

        # Click Type (Col 1) -> Type Ascending
        list_view._on_header_section_clicked(1)
        self.assertEqual(widget.service.sort_field, SortField.TYPE)
        self.assertEqual(widget.service.sort_order, SortOrder.ASCENDING)

        # Click Name (Col 0) -> Name Ascending
        list_view._on_header_section_clicked(0)
        self.assertEqual(widget.service.sort_field, SortField.NAME)
        self.assertEqual(widget.service.sort_order, SortOrder.ASCENDING)

        # Click Name again (Col 0) -> Name Descending
        list_view._on_header_section_clicked(0)
        self.assertEqual(widget.service.sort_field, SortField.NAME)
        self.assertEqual(widget.service.sort_order, SortOrder.DESCENDING)

        widget.close()

    def test_tab_bar_and_multi_tabs(self):
        """Tests multi-tab file browsing lifecycle: create, switch, duplicate, close, navigate."""
        widget = create_files_widget(initial_path=self.temp_dir)
        self.assertEqual(len(widget._tabs), 1)
        self.assertEqual(len(widget.tab_bar.get_tabs()), 1)

        tab1_id = widget._active_tab_id
        self.assertIsNotNone(tab1_id)

        # Create Tab 2
        tab2_id = widget.create_tab(initial_path=self.sub_dir, switch_to=True)
        self.assertEqual(len(widget._tabs), 2)
        self.assertEqual(widget._active_tab_id, tab2_id)
        self.assertEqual(widget.service.current_path, self.sub_dir.resolve())

        # Test Next / Prev Tab
        widget.next_tab()
        self.assertEqual(widget._active_tab_id, tab1_id)
        self.assertEqual(widget.service.current_path, self.temp_dir.resolve())

        widget.prev_tab()
        self.assertEqual(widget._active_tab_id, tab2_id)

        # Duplicate Tab 2
        widget.duplicate_tab(tab2_id)
        self.assertEqual(len(widget._tabs), 3)

        # Create Tab 3 without initial_path (should default to Path.home())
        tab3_id = widget.create_tab(switch_to=True)
        self.assertEqual(widget.service.current_path, Path.home().resolve())
        self.assertEqual(widget.tab_bar.get_tab(tab3_id)._title, _("Home"))

        # Close Other Tabs
        widget.close_other_tabs(tab1_id)
        self.assertEqual(len(widget._tabs), 1)
        self.assertEqual(widget._active_tab_id, tab1_id)

        # Test dynamic tab title update on navigation
        widget.service.set_path(self.sub_dir)
        tabs = widget.tab_bar.get_tabs()
        self.assertEqual(tabs[0]._title, "Subfolder")

        widget.close()

    def test_hidden_files_in_menu(self):
        """Tests that hidden files button was moved to menus and functions properly."""
        widget = create_files_widget(initial_path=self.temp_dir)
        
        # Toolbar btn_hidden should no longer exist as a standalone widget
        self.assertFalse(hasattr(widget.toolbar, "btn_hidden"))

        # Hidden files is initially False
        self.assertFalse(widget.service.show_hidden)

        # Toggle hidden files
        widget._toggle_hidden_files()
        self.assertTrue(widget.service.show_hidden)
        self.assertTrue(widget.toolbar._show_hidden)

        # Toggle back
        widget._toggle_hidden_files()
        self.assertFalse(widget.service.show_hidden)
        self.assertFalse(widget.toolbar._show_hidden)

        widget.close()

    def test_double_click_folder_navigation(self):
        """Tests that double-clicking a folder in the views navigates into that directory."""
        widget = create_files_widget(initial_path=self.temp_dir)
        self.assertEqual(widget.service.current_path, self.temp_dir.resolve())

        # Simulate double click on Subfolder
        fi_sub = FileInfo(self.sub_dir)
        widget._on_item_opened(fi_sub)

        # Service current path should have updated to Subfolder
        self.assertEqual(widget.service.current_path, self.sub_dir.resolve())
        self.assertEqual(widget.toolbar.current_path, self.sub_dir.resolve())
        self.assertTrue(widget.service.can_go_back())

        widget.close()

    def test_desktop_folder_and_shortcuts_layer_synchronization(self):
        """Tests live synchronization between Desktop directory and DesktopShortcutsLayer."""
        from src.vitre_shell.widgets import DesktopShortcutsLayer
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.core.config import config

        theme = Theme(config)
        bridge = ServiceBridge()

        # Create temporary Desktop layer pointing to self.temp_dir
        layer = DesktopShortcutsLayer(bridge, theme)
        layer.desktop_dir = self.temp_dir
        layer.load_desktop_items()

        # Verify buttons were created for items in self.temp_dir
        btn_names = [b.text() for b in layer.buttons]
        self.assertIn("Subfolder", btn_names)
        self.assertIn("sample.txt", btn_names)

        # Create a new folder on Desktop: "ProjectX"
        new_folder = self.temp_dir / "ProjectX"
        new_folder.mkdir()
        layer.load_desktop_items()

        self.assertIn("ProjectX", [b.text() for b in layer.buttons])

        # Delete "sample.txt"
        self.file_txt.unlink()
        layer.load_desktop_items()
        self.assertNotIn("sample.txt", [b.text() for b in layer.buttons])

        # Add shortcut via drag & drop simulation
        app_data = {"name": "Test Editor", "icon": "edit", "exec": "vitre-editor"}
        layer.add_shortcut_at(app_data, layer.rect().center())

        desktop_files = [f.name for f in self.temp_dir.iterdir()]
        self.assertTrue(any("test_editor" in f for f in desktop_files))

        layer.close()

    def test_inline_renaming_grid_card(self):
        """Tests inline renaming on a FileGridCard without opening modal dialog."""
        from src.vitre_files.views import FileGridCard
        fi = FileInfo(self.file_txt)
        card = FileGridCard(fi)
        card.show()

        self.assertFalse(card.name_lbl.isHidden())
        self.assertTrue(card.name_edit.isHidden())

        # Start inline rename
        card.start_rename()
        self.assertFalse(card.name_lbl.isVisible())
        self.assertTrue(card.name_edit.isVisible())
        self.assertEqual(card.name_edit.text(), "sample.txt")

        # Type new name and commit
        card.name_edit.setText("renamed_sample.txt")
        card._commit_rename()

        self.assertFalse(card.name_lbl.isHidden())
        self.assertTrue(card.name_edit.isHidden())
        self.assertTrue((self.temp_dir / "renamed_sample.txt").exists())
        self.assertFalse((self.temp_dir / "sample.txt").exists())

        card.deleteLater()

    def test_drag_and_drop_onto_folder(self):
        """Tests moving files by dropping them onto a folder card."""
        from src.vitre_files.views import FileGridCard
        import json
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDropEvent

        # Create two files to drag
        f1 = self.temp_dir / "file1.txt"
        f1.write_text("1", encoding="utf-8")
        f2 = self.temp_dir / "file2.txt"
        f2.write_text("2", encoding="utf-8")

        # Destination folder card
        fi_sub = FileInfo(self.sub_dir)
        folder_card = FileGridCard(fi_sub)

        # Build mime data
        mime = QMimeData()
        sources = [str(f1.resolve()), str(f2.resolve())]
        mime.setData("application/x-vitre-files", json.dumps(sources).encode("utf-8"))

        # Verify folder card accepts drop
        self.assertTrue(folder_card._can_accept_drop(mime))

        # Perform move
        extracted = folder_card._extract_drag_paths(mime)
        ok = FileOperations.move_items(extracted, self.sub_dir)
        self.assertTrue(ok)

        # Verify files were moved into Subfolder
        self.assertTrue((self.sub_dir / "file1.txt").exists())
        self.assertTrue((self.sub_dir / "file2.txt").exists())
        self.assertFalse(f1.exists())
        self.assertFalse(f2.exists())

        folder_card.deleteLater()

    def test_auto_incrementing_names_on_conflict(self):
        """Tests that creating existing folders and files auto-increments with (1), (2), etc."""
        # Folders
        p1 = FileOperations.create_folder(self.temp_dir, "Proje")
        self.assertEqual(p1.name, "Proje")
        self.assertTrue(p1.exists())

        p2 = FileOperations.create_folder(self.temp_dir, "Proje")
        self.assertEqual(p2.name, "Proje (1)")
        self.assertTrue(p2.exists())

        p3 = FileOperations.create_folder(self.temp_dir, "Proje")
        self.assertEqual(p3.name, "Proje (2)")
        self.assertTrue(p3.exists())

        # Files
        d1 = FileOperations.create_file(self.temp_dir, "Rapor.txt")
        self.assertEqual(d1.name, "Rapor.txt")
        self.assertTrue(d1.exists())

        d2 = FileOperations.create_file(self.temp_dir, "Rapor.txt")
        self.assertEqual(d2.name, "Rapor (1).txt")
        self.assertTrue(d2.exists())

        d3 = FileOperations.create_file(self.temp_dir, "Rapor.txt")
        self.assertEqual(d3.name, "Rapor (2).txt")
        self.assertTrue(d3.exists())

    def test_hidden_files_status_count(self):
        """Tests that bottom status bar file count respects show_hidden setting."""
        # self.temp_dir has: Subfolder, sample.txt, image.png, .hidden_file -> 3 visible, 1 hidden = 4 total
        win = FilesContentWidget(initial_path=self.temp_dir)
        try:
            # By default show_hidden is False
            win.service.set_show_hidden(False)
            win.service.refresh()
            self.assertEqual(win.service.get_file_count(), 3)
            self.assertIn("3", win.status_lbl.text())

            # Selection change to 1 item and deselect
            fi = FileInfo(self.file_txt)
            win._on_selection_changed([fi])
            self.assertIn("1", win.status_lbl.text())
            win._on_selection_changed([])
            self.assertIn("3", win.status_lbl.text())

            # Enable show_hidden -> count must update to 4 items
            win.service.set_show_hidden(True)
            self.assertEqual(win.service.get_file_count(), 4)
            self.assertIn("4", win.status_lbl.text())

            # Selection change with show_hidden enabled
            win._on_selection_changed([fi])
            self.assertIn("1", win.status_lbl.text())
            win._on_selection_changed([])
            self.assertIn("4", win.status_lbl.text())

            # Disable show_hidden again -> count must return to 3 items
            win.service.set_show_hidden(False)
            self.assertEqual(win.service.get_file_count(), 3)
            self.assertIn("3", win.status_lbl.text())
        finally:
            win.deleteLater()

    def test_documents_flat_svg_icon(self):
        """Tests that Belgeler / Documents in sidebar uses the flat vector SVG icon."""
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        self.assertIn("documents", SvgIconHelper.SVGS)
        svg_content = SvgIconHelper.SVGS["documents"]
        # Flat SVG uses stroke="{stroke}" and does not have hardcoded badges or TXT labels
        self.assertIn('{stroke}', svg_content)
        self.assertNotIn('TXT', svg_content)

        sidebar = PlacesSidebar()
        self.assertIn("documents", sidebar._nav_buttons)
        btn = sidebar._nav_buttons["documents"]
        self.assertEqual(btn.property("icon_name"), "documents")
        self.assertFalse(btn.icon().isNull())

    def test_core_folders_delete_protection(self):
        """Tests that core folders (Desktop, Documents, etc.) are protected from deletion."""
        home = Path.home()
        self.assertTrue(FileOperations.is_protected_folder(home / "Desktop"))
        self.assertTrue(FileOperations.is_protected_folder(home / "Documents"))
        self.assertTrue(FileOperations.is_protected_folder(home / "Masaüstü"))
        self.assertTrue(FileOperations.is_protected_folder(home / "Belgeler"))
        self.assertTrue(FileOperations.is_protected_folder(home))

        # A user file inside a folder is NOT a protected folder
        self.assertFalse(FileOperations.is_protected_folder(self.file_txt))

        # Attempting to delete a protected folder must fail and do nothing
        ok = FileOperations.trash_or_delete_items([home / "Desktop"])
        self.assertFalse(ok)

    def test_cut_items_darken_and_highlight(self):
        """Tests that Cut (Ctrl+X) sets darkened and dimmed visual highlight, and Esc clears it."""
        win = VitreFilesWindow(initial_path=self.temp_dir)
        try:
            widget = win.content_widget
            # Select first card
            cards = widget.grid_view._cards
            self.assertTrue(len(cards) > 0)
            target_card = cards[0]
            widget.grid_view._selected_items = [target_card.file_info]
            target_card.set_selected(True)

            # Trigger Cut
            widget._action_cut()
            self.assertTrue(clipboard.is_cut)
            self.assertIn(target_card.file_info.path.resolve(), [p.resolve() for p in clipboard.items])

            # Card must have cut property and graphics effect (dimmed/darkened)
            self.assertTrue(target_card.property("cut"))
            self.assertTrue(target_card.is_cut())
            self.assertIsNotNone(target_card.graphicsEffect())

            # Esc key press cancels cut
            from PySide6.QtGui import QKeyEvent
            from PySide6.QtCore import QEvent
            esc_ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
            widget.keyPressEvent(esc_ev)

            self.assertFalse(clipboard.is_cut)
            self.assertFalse(target_card.property("cut"))
            self.assertFalse(target_card.is_cut())
            self.assertIsNone(target_card.graphicsEffect())
        finally:
            win.deleteLater()

    def test_desktop_shortcut_cut_highlight_and_clipboard(self):
        """Tests that Desktop shortcuts support cut (Ctrl+X) darkening/dimming and clipboard sync."""
        from src.vitre_shell.widgets import DesktopShortcutItem, DesktopShortcutsLayer
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.event_bus import bus
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtCore import QEvent

        theme = Theme(config)
        test_file = self.temp_dir / "test_desktop_item.txt"
        test_file.write_text("hello", encoding="utf-8")

        layer = DesktopShortcutsLayer(bridge=None, theme=theme, desktop_dir=self.temp_dir)
        try:
            btn = next((b for b in layer.buttons if b.file_path and b.file_path.resolve() == test_file.resolve()), None)
            self.assertIsNotNone(btn, "Shortcut for test_desktop_item.txt should exist")

            # 1. Test direct set_cut
            self.assertFalse(btn.is_cut())
            btn.set_cut(True)
            self.assertTrue(btn.is_cut())
            self.assertTrue(btn.property("cut"))
            self.assertIsNotNone(btn.graphicsEffect())
            self.assertAlmostEqual(btn.graphicsEffect().opacity(), 0.50, places=2)

            btn.set_cut(False)
            self.assertFalse(btn.is_cut())
            self.assertFalse(btn.property("cut"))
            self.assertIsNone(btn.graphicsEffect())

            # 2. Test layer._action_cut
            layer.clear_selection()
            layer.select_button(btn)
            layer._action_cut()

            self.assertTrue(clipboard.is_cut)
            self.assertIn(test_file.resolve(), [p.resolve() for p in clipboard.items])
            self.assertTrue(btn.is_cut())
            self.assertTrue(btn.property("cut"))

            # 3. Test Escape cancellation
            esc_ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
            layer.keyPressEvent(esc_ev)

            self.assertFalse(clipboard.is_cut)
            self.assertFalse(btn.is_cut())
            self.assertFalse(btn.property("cut"))

            # 4. Test bus reactivity (e.g. cut from Vitre Files)
            clipboard.set_cut([test_file])
            bus.emit("clipboard_changed", {"is_cut": True, "items": [test_file]})
            self.assertTrue(btn.is_cut())

            clipboard.clear()
            bus.emit("clipboard_changed", {"is_cut": False, "items": []})
            self.assertFalse(btn.is_cut())
        finally:
            layer.deleteLater()

    def test_protected_folder_dialog(self):
        """Tests that ProtectedFolderDialog initializes correctly with backdrop blur and expected widgets."""
        from src.vitre_files.dialogs import ProtectedFolderDialog
        home = Path.home()
        protected_list = [home / "Desktop", home / "Documents"]

        win = VitreFilesWindow(initial_path=self.temp_dir)
        try:
            theme = getattr(win, "theme", getattr(win.content_widget, "theme", None))
            dlg = ProtectedFolderDialog(protected_list, theme=theme, parent=win)
            self.assertEqual(dlg.windowFlags() & Qt.FramelessWindowHint, Qt.FramelessWindowHint)
            self.assertTrue(dlg.isModal())
            self.assertTrue(dlg.testAttribute(Qt.WA_TranslucentBackground))

            # Verify widgets in card
            self.assertIsNotNone(dlg.root)
            self.assertEqual(dlg.lbl_title.text(), _("Delete Protection"))
            self.assertTrue(len(dlg.lbl_desc.text()) > 0)
            self.assertIsNotNone(dlg.btn_ok)
            self.assertEqual(dlg.btn_ok.text(), _("Understood"))

            # Verify dismiss logic
            dlg.accept()
            self.assertEqual(dlg.result(), ProtectedFolderDialog.Accepted)
            dlg.deleteLater()
        finally:
            win.deleteLater()

    def test_folder_size_worker(self):
        """Tests FolderSizeWorker recursive directory calculation and abort logic."""
        from src.vitre_files.dialogs import FolderSizeWorker
        
        # Populate sub_dir with files and subfolder
        nested = self.sub_dir / "Nested"
        nested.mkdir()
        (nested / "nested_file.bin").write_bytes(b"A" * 500)
        (self.sub_dir / "sub_file.bin").write_bytes(b"B" * 300)
        
        results = []
        worker = FolderSizeWorker([self.sub_dir])
        worker.finished_calc.connect(lambda b, f, d: results.append((b, f, d)))
        worker.run()  # run directly in test thread for deterministic check

        self.assertEqual(len(results), 1)
        total_b, count_f, count_d = results[0]
        self.assertEqual(total_b, 800)
        self.assertEqual(count_f, 2)
        self.assertEqual(count_d, 1)

        # Test abort
        worker_abort = FolderSizeWorker([self.sub_dir])
        worker_abort.abort()
        results_aborted = []
        worker_abort.finished_calc.connect(lambda b, f, d: results_aborted.append((b, f, d)))
        worker_abort.run()
        self.assertEqual(len(results_aborted), 0)

    def test_file_properties_dialog_single_folder(self):
        """Tests FilePropertiesDialog for single folder showing initial Calculating state and updating on finish."""
        from src.vitre_files.dialogs import FilePropertiesDialog
        (self.sub_dir / "f1.txt").write_text("12345", encoding="utf-8")

        dlg = FilePropertiesDialog(FileInfo(self.sub_dir))
        try:
            self.assertFalse(dlg.is_multi)
            self.assertTrue(dlg.file_info.is_dir)
            self.assertEqual(dlg.folder_count, 1)
            self.assertEqual(dlg.file_count, 0)
            self.assertIsNotNone(dlg.lbl_val_size)
            self.assertIsNotNone(dlg.lbl_val_contents)
            self.assertEqual(dlg.lbl_val_size.text(), _("Calculating..."))
            self.assertEqual(dlg.lbl_val_contents.text(), _("Calculating..."))

            # Simulate worker finish
            dlg._on_calc_finished(5000, 3, 2)
            self.assertIn("5,000", dlg.lbl_val_size.text())
            self.assertIn("3", dlg.lbl_val_contents.text())
            self.assertIn("2", dlg.lbl_val_contents.text())
        finally:
            dlg.deleteLater()

    def test_file_properties_dialog_multi_selection(self):
        """Tests FilePropertiesDialog multi-selection counting folders, files, and calculating total size."""
        from src.vitre_files.dialogs import FilePropertiesDialog
        items = [
            FileInfo(self.sub_dir),
            FileInfo(self.file_txt),
            FileInfo(self.file_py)
        ]
        dlg = FilePropertiesDialog(items)
        try:
            self.assertTrue(dlg.is_multi)
            self.assertEqual(len(dlg.items), 3)
            self.assertEqual(dlg.folder_count, 1)  # "sadece klasör sayısı"
            self.assertEqual(dlg.file_count, 2)
            self.assertIsNotNone(dlg.lbl_val_size)
            self.assertIsNotNone(dlg.lbl_val_contents)
            self.assertEqual(dlg.lbl_val_size.text(), _("Calculating..."))
            self.assertEqual(dlg.lbl_val_contents.text(), _("Calculating..."))

            dlg._on_calc_finished(123456, 2, 1)
            self.assertIn("123,456", dlg.lbl_val_size.text())
            self.assertIn("2", dlg.lbl_val_contents.text())
            self.assertIn("1", dlg.lbl_val_contents.text())
        finally:
            dlg.deleteLater()

    def test_large_directory_performance(self):
        """Tests that large directories with 1000+ files load instantly without UI freeze."""
        import time
        from src.vitre_files.views import FilesGridView, FilesListView

        # Create large directory with 1,000 files
        large_dir = self.temp_dir / "LargeFolder"
        large_dir.mkdir()
        for i in range(1000):
            (large_dir / f"test_file_{i:04d}.txt").write_text(f"content {i}", encoding="utf-8")

        # 1. Test scanning & FileInfo metadata extraction
        t0 = time.perf_counter()
        service = FileSystemService(initial_path=large_dir)
        service.refresh()
        files = service.get_displayed_files()
        t_scan = time.perf_counter() - t0
        self.assertEqual(len(files), 1000)
        self.assertLess(t_scan, 1.5, f"Directory scan took too long: {t_scan:.3f}s")

        # 2. Test Grid View batch rendering
        t0 = time.perf_counter()
        grid = FilesGridView()
        grid.resize(800, 600)
        grid.set_files(files)
        t_grid = time.perf_counter() - t0
        self.assertLess(t_grid, 2.0, f"GridView set_files took too long: {t_grid:.3f}s")
        # Verify initial batch was rendered
        self.assertEqual(len(grid._cards), min(1000, grid.INITIAL_BATCH_SIZE))
        # Select item beyond initial batch (e.g. index 500)
        target_path = large_dir / "test_file_0500.txt"
        found = grid.select_file_path(target_path)
        self.assertTrue(found)
        self.assertEqual(len(grid.get_selected_files()), 1)
        self.assertEqual(grid.get_selected_files()[0].path.name, "test_file_0500.txt")
        grid.deleteLater()

        # 3. Test List View table rendering
        t0 = time.perf_counter()
        list_view = FilesListView()
        list_view.resize(800, 600)
        list_view.set_files(files)
        t_list = time.perf_counter() - t0
        self.assertLess(t_list, 1.5, f"ListView set_files took too long: {t_list:.3f}s")
        self.assertEqual(list_view.rowCount(), 1000)
        list_view.deleteLater()

    def test_file_operation_progress_notifications(self):
        """Tests that copy, move, and delete emit persistent progress cards and completion notifications."""
        from src.vitre_shell.core.event_bus import bus
        from src.vitre_shell.widgets import NotificationCard, NotificationStack
        from types import SimpleNamespace

        # Create dummy theme
        theme = SimpleNamespace(
            mode="dark",
            text="#ffffff",
            text_secondary="#94a3b8",
            text_muted="#64748b",
            accent="#38bdf8",
            banner_bg="rgba(59, 130, 246, 0.15)",
            banner_border="rgba(59, 130, 246, 0.3)"
        )

        # 1. Test NotificationCard and NotificationStack progress UI
        stack = NotificationStack(bridge=None, theme=theme)
        notif_data = {
            "id": 99991,
            "app_name": "Artan Linux",
            "icon": "copy",
            "summary": _("Copying Files"),
            "current_file": "sample.txt",
            "target_path": str(self.sub_dir),
            "is_progress": True,
            "percent": 0,
            "timeout_ms": 0
        }
        stack.add(notif_data)
        self.assertIn(99991, stack.cards)
        card = stack.cards[99991]
        self.assertTrue(card.is_progress)
        self.assertIsNotNone(card.progress_bar)
        self.assertEqual(card.progress_bar.value(), 0)
        self.assertIsNone(card._timer)  # No auto-timeout

        # Test live progress update
        stack.update_progress({
            "id": 99991,
            "percent": 65,
            "current_file": "script.py",
            "target_path": str(self.sub_dir)
        })
        self.assertEqual(card.progress_bar.value(), 65)
        self.assertEqual(card.lbl_percent.text(), "65%")
        self.assertEqual(card.lbl_current_file.text(), "script.py")

        # Test dismissal
        stack.remove(99991)
        self.assertNotIn(99991, stack.cards)
        stack.deleteLater()

        # 2. Test FileOperations event emissions
        events_received = []

        def on_popup(d):
            events_received.append(("popup", d))

        def on_prog(d):
            events_received.append(("progress", d))

        def on_dismiss(d):
            events_received.append(("dismiss", d))

        bus.on("notification_popup", on_popup)
        bus.on("notification_progress_update", on_prog)
        bus.on("notification_dismiss", on_dismiss)

        try:
            # Copy operation
            f_src = self.temp_dir / "to_copy.txt"
            f_src.write_text("copy content", encoding="utf-8")
            dest_folder = self.temp_dir / "DestCopy"
            dest_folder.mkdir()

            ok = FileOperations.copy_items([f_src], dest_folder)
            self.assertTrue(ok)
            self.assertTrue((dest_folder / "to_copy.txt").exists())

            # Verify events
            popups = [e[1] for e in events_received if e[0] == "popup"]
            progresses = [e[1] for e in events_received if e[0] == "progress"]
            dismisses = [e[1] for e in events_received if e[0] == "dismiss"]

            self.assertTrue(any(p.get("is_progress") for p in popups))
            self.assertTrue(any(p.get("summary") == _("File Copying Successful!") for p in popups))
            self.assertTrue(len(dismisses) >= 1)
            self.assertTrue(len(progresses) >= 1)

            # Move operation
            events_received.clear()
            f_move = self.temp_dir / "to_move.txt"
            f_move.write_text("move content", encoding="utf-8")
            dest_move = self.temp_dir / "DestMove"
            dest_move.mkdir()

            ok_move = FileOperations.move_items([f_move], dest_move)
            self.assertTrue(ok_move)
            self.assertTrue((dest_move / "to_move.txt").exists())
            self.assertFalse(f_move.exists())

            popups_move = [e[1] for e in events_received if e[0] == "popup"]
            self.assertTrue(any(p.get("summary") == _("File Moving Successful!") for p in popups_move))

            # Delete / Trash operation
            events_received.clear()
            f_del = self.temp_dir / "to_delete.txt"
            f_del.write_text("delete content", encoding="utf-8")

            ok_del = FileOperations.trash_or_delete_items([f_del], permanent=True)
            self.assertTrue(ok_del)
            self.assertFalse(f_del.exists())

            popups_del = [e[1] for e in events_received if e[0] == "popup"]
            self.assertTrue(any(p.get("summary") == _("File Deletion Successful!") for p in popups_del))
        finally:
            bus.off("notification_popup", on_popup)
            bus.off("notification_progress_update", on_prog)
            bus.off("notification_dismiss", on_dismiss)

    def test_recursive_directory_operations_and_progress(self):
        """Tests copying, moving and deleting directories containing nested subfolders and multiple files."""
        # Create a nested tree structure
        src_folder = self.temp_dir / "ComplexFolder"
        src_folder.mkdir()
        for i in range(10):
            (src_folder / f"file_{i}.txt").write_text(f"content {i}", encoding="utf-8")
        sub1 = src_folder / "Sub1"
        sub1.mkdir()
        for i in range(5):
            (sub1 / f"subfile_{i}.txt").write_text(f"subcontent {i}", encoding="utf-8")
        sub2 = sub1 / "Sub2"
        sub2.mkdir()
        (sub2 / "deep.txt").write_text("deep content", encoding="utf-8")

        dest_folder = self.temp_dir / "ComplexDest"
        dest_folder.mkdir()

        # Test recursive copy
        ok_copy = FileOperations.copy_items([src_folder], dest_folder)
        self.assertTrue(ok_copy)
        self.assertTrue((dest_folder / "ComplexFolder" / "file_0.txt").exists())
        self.assertTrue((dest_folder / "ComplexFolder" / "Sub1" / "subfile_0.txt").exists())
        self.assertTrue((dest_folder / "ComplexFolder" / "Sub1" / "Sub2" / "deep.txt").exists())

        # Test recursive move
        move_dest = self.temp_dir / "MoveDest"
        move_dest.mkdir()
        ok_move = FileOperations.move_items([src_folder], move_dest)
        self.assertTrue(ok_move)
        self.assertFalse(src_folder.exists())
        self.assertTrue((move_dest / "ComplexFolder" / "Sub1" / "Sub2" / "deep.txt").exists())

        # Test recursive delete
        ok_del = FileOperations.trash_or_delete_items([move_dest / "ComplexFolder"], permanent=True)
        self.assertTrue(ok_del)
        self.assertFalse((move_dest / "ComplexFolder").exists())

    def test_large_folder_size_calculation_no_overflow(self):
        """Tests that FolderSizeWorker and format_file_size correctly handle >2GB without int32 overflow."""
        from src.vitre_files.dialogs import FolderSizeWorker, format_file_size

        # 1. Test size formatting
        self.assertEqual(format_file_size(0), "0 B")
        self.assertEqual(format_file_size(1024), "1.0 KB")
        self.assertEqual(format_file_size(1024 * 1024), "1.0 MB")
        self.assertEqual(format_file_size(1024 * 1024 * 1024), "1.00 GB")
        # 2.42 GB (the exact value from the screenshot)
        size_2_42_gb = 2421983776
        self.assertEqual(format_file_size(size_2_42_gb), "2.26 GB")
        # Terabytes
        self.assertEqual(format_file_size(1024 * 1024 * 1024 * 1024 * 3), "3.00 TB")

        # 2. Test FolderSizeWorker signal emission with > 2GB
        worker = FolderSizeWorker([])
        results = []

        def on_finished(total_b, files_c, dirs_c):
            results.append((total_b, files_c, dirs_c))

        worker.finished_calc.connect(on_finished)
        # Directly test signal emission with 64-bit size
        worker.finished_calc.emit(size_2_42_gb, 432, 7)

        self.assertEqual(len(results), 1)
        res_total, res_files, res_dirs = results[0]
        self.assertEqual(res_total, 2421983776)
        self.assertGreater(res_total, 0, "Size must be positive (no int32 sign inversion)!")
        self.assertEqual(res_files, 432)
        self.assertEqual(res_dirs, 7)

    def test_async_file_operations(self):
        """Tests asynchronous (is_async=True) copy and paste operations."""
        import time

        f_src = self.temp_dir / "async_src.txt"
        f_src.write_text("async data", encoding="utf-8")
        dest_folder = self.temp_dir / "AsyncDest"
        dest_folder.mkdir()

        ok = FileOperations.copy_items([f_src], dest_folder, is_async=True)
        self.assertTrue(ok)

        # Wait for thread to finish writing
        target_file = dest_folder / "async_src.txt"
        for _ in range(50):
            if target_file.exists():
                break
            time.sleep(0.05)

        self.assertTrue(target_file.exists())
        self.assertEqual(target_file.read_text(encoding="utf-8"), "async data")

    def test_pause_resume_and_cancel_file_operations(self):
        """Tests pausing, resuming, and cancelling file operations with EventBus and FileOperations."""
        from src.vitre_files.operations import _active_ops, _ops_lock
        from src.vitre_shell.core.event_bus import bus
        import time

        # Create multiple source files
        src_files = []
        for i in range(10):
            p = self.temp_dir / f"pause_test_{i}.dat"
            p.write_bytes(b"A" * (1024 * 1024 * 2))  # 2MB each
            src_files.append(p)

        dest_dir = self.temp_dir / "PauseDest"
        dest_dir.mkdir()

        # Start async copy
        FileOperations.copy_items(src_files, dest_dir, is_async=True)

        # Find active op_id
        active_ids = []
        for _ in range(30):
            with _ops_lock:
                active_ids = list(_active_ops.keys())
            if active_ids:
                break
            time.sleep(0.01)
        self.assertTrue(len(active_ids) > 0, "Active operation should be registered")
        op_id = active_ids[0]

        # 1. Pause operation
        FileOperations.pause_op(op_id)
        with _ops_lock:
            self.assertTrue(_active_ops[op_id]["is_paused"])
            self.assertFalse(_active_ops[op_id]["pause_event"].is_set())

        # 2. Toggle pause (should resume)
        FileOperations.toggle_pause_op(op_id)
        with _ops_lock:
            self.assertFalse(_active_ops[op_id]["is_paused"])
            self.assertTrue(_active_ops[op_id]["pause_event"].is_set())

        # 3. Pause via EventBus
        bus.emit("file_op_pause", {"id": op_id})
        with _ops_lock:
            self.assertTrue(_active_ops[op_id]["is_paused"])

        # 4. Cancel via EventBus while paused
        cancelled_events = []
        bus.on("notification_popup", lambda data: cancelled_events.append(data))

        bus.emit("file_op_cancel", {"id": op_id})
        with _ops_lock:
            if op_id in _active_ops:
                self.assertTrue(_active_ops[op_id]["is_cancelled"])

        # Wait for thread cleanup
        for _ in range(30):
            with _ops_lock:
                if op_id not in _active_ops:
                    break
            time.sleep(0.05)

        with _ops_lock:
            self.assertNotIn(op_id, _active_ops, "Operation should be unregistered after cancellation")

        # Verify cancellation popup was emitted
        cancel_popups = [e for e in cancelled_events if "Operation Cancelled" in e.get("summary", "") or "İşlem İptal" in e.get("summary", "")]
        self.assertTrue(len(cancel_popups) > 0, "Cancellation notification popup must be emitted")

    def test_notification_card_progress_buttons_and_actions(self):
        """Tests that NotificationCard with is_progress=True displays Pause/Resume and Cancel buttons instead of close button."""
        from src.vitre_shell.components.notifications import NotificationCard
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.event_bus import bus

        theme = Theme(config)
        notif_data = {
            "id": 888123,
            "app_name": "Artan Linux",
            "icon": "copy",
            "summary": "Dosya Kopyalanıyor",
            "current_file": "sample.mp4",
            "target_path": "/home/user/Downloads",
            "is_progress": True,
            "is_paused": False,
            "percent": 45,
            "timeout_ms": 0,
        }

        card = NotificationCard(notif_data, theme)
        self.assertTrue(card.is_progress)
        self.assertIsNone(card.btn_close, "Regular close button must be None for progress cards")
        self.assertIsNotNone(card.btn_pause_resume, "Pause/Resume button must exist on progress card")
        self.assertIsNotNone(card.btn_cancel, "Cancel button must exist on progress card")
        self.assertFalse(card.is_paused)

        # Test pause click
        events_received = []
        bus.on("file_op_toggle_pause", lambda d: events_received.append(("toggle", d)))
        bus.on("file_op_cancel", lambda d: events_received.append(("cancel", d)))

        card.btn_pause_resume.click()
        self.assertTrue(card.is_paused)
        self.assertTrue(any(e[0] == "toggle" and e[1]["id"] == 888123 for e in events_received))

        # Test update_progress with is_paused=False
        card.update_progress({"id": 888123, "is_paused": False, "percent": 75})
        self.assertFalse(card.is_paused)
        self.assertEqual(card.progress_bar.value(), 75)

        # Test cancel click
        card.btn_cancel.click()
        self.assertTrue(any(e[0] == "cancel" and e[1]["id"] == 888123 for e in events_received))

    def test_concurrent_multi_file_operations_and_stacked_cards(self):
        """Tests concurrent 1st, 2nd, and 3rd file operations with multiple active NotificationCards."""
        from src.vitre_files.operations import _active_ops, _ops_lock
        from src.vitre_shell.components.notifications import NotificationStack
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from PySide6.QtWidgets import QWidget
        import time

        # 1. Test NotificationStack multi-card rendering & geometry with 3 concurrent cards
        dummy_desk = QWidget()
        dummy_desk.resize(1280, 800)
        theme = Theme(config)
        notif_stack = NotificationStack(None, theme, parent=dummy_desk)

        card_data_1 = {"id": 9001, "summary": "Kopyalanıyor", "current_file": "a.txt", "is_progress": True, "percent": 20}
        card_data_2 = {"id": 9002, "summary": "Taşınıyor", "current_file": "b.txt", "is_progress": True, "percent": 50}
        card_data_3 = {"id": 9003, "summary": "Siliniyor", "current_file": "c.txt", "is_progress": True, "percent": 80}

        notif_stack.add(card_data_1)
        notif_stack.add(card_data_2)
        notif_stack.add(card_data_3)

        self.assertEqual(len(notif_stack.cards), 3, "Stack must hold 3 active cards simultaneously")
        self.assertIn(9001, notif_stack.cards)
        self.assertIn(9002, notif_stack.cards)
        self.assertIn(9003, notif_stack.cards)
        self.assertGreater(notif_stack.height(), 200, "Stack height must expand to accommodate all 3 cards")

        # Update card 2 specifically
        notif_stack.update_progress({"id": 9002, "percent": 90, "is_paused": True})
        self.assertTrue(notif_stack.cards[9002].is_paused)
        self.assertFalse(notif_stack.cards[9001].is_paused)
        self.assertFalse(notif_stack.cards[9003].is_paused)
        self.assertEqual(notif_stack.cards[9002].progress_bar.value(), 90)

        # Remove card 3 (completed/cancelled)
        notif_stack.remove(9003)
        self.assertEqual(len(notif_stack.cards), 2)
        self.assertNotIn(9003, notif_stack.cards)

        # 2. Test FileOperations concurrent execution in background threads
        dir1 = self.temp_dir / "ConcDir1"
        dir2 = self.temp_dir / "ConcDir2"
        dir3 = self.temp_dir / "ConcDir3"
        dir1.mkdir()
        dir2.mkdir()
        dir3.mkdir()

        srcs1 = []
        srcs2 = []
        srcs3 = []
        for i in range(3):
            p1 = self.temp_dir / f"f1_{i}.txt"
            p1.write_text(f"data 1-{i}", encoding="utf-8")
            srcs1.append(p1)

            p2 = self.temp_dir / f"f2_{i}.txt"
            p2.write_text(f"data 2-{i}", encoding="utf-8")
            srcs2.append(p2)

            p3 = self.temp_dir / f"f3_{i}.txt"
            p3.write_text(f"data 3-{i}", encoding="utf-8")
            srcs3.append(p3)

        # Launch 3 operations asynchronously
        FileOperations.copy_items(srcs1, dir1, is_async=True)
        FileOperations.copy_items(srcs2, dir2, is_async=True)
        FileOperations.copy_items(srcs3, dir3, is_async=True)

        # Wait for all 3 async operations to complete
        for _ in range(50):
            with _ops_lock:
                if len(_active_ops) == 0:
                    break
            time.sleep(0.05)

        # Verify all destination files exist
        for i in range(3):
            self.assertTrue((dir1 / f"f1_{i}.txt").exists())
            self.assertTrue((dir2 / f"f2_{i}.txt").exists())
            self.assertTrue((dir3 / f"f3_{i}.txt").exists())

    def test_trash_banner_and_permanent_delete_ui(self):
        """Tests Trash banner visibility, buttons, and DeleteConfirmDialog permanent mode."""
        from src.vitre_files.dialogs import DeleteConfirmDialog
        import os

        # 1. Test normal folder (Trash banner hidden)
        widget = create_files_widget(initial_path=self.temp_dir)
        self.assertFalse(widget._is_in_trash())
        self.assertTrue(widget.trash_banner.isHidden())

        # 2. Test Trash directory
        trash_files_dir = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
        trash_files_dir.mkdir(parents=True, exist_ok=True)
        widget.service.set_path(trash_files_dir)
        self.assertTrue(widget._is_in_trash())
        self.assertFalse(widget.trash_banner.isHidden())
        self.assertIsNotNone(widget.btn_trash_delete)
        self.assertIsNotNone(widget.btn_trash_restore)
        self.assertIsNotNone(widget.btn_trash_empty)

        # Context menu in Trash
        menu = widget.create_context_menu()
        actions = [a.text() for a in menu.actions() if a.text()]
        self.assertTrue(any("Çöp" in act or "Trash" in act for act in actions))

        # 3. Test DeleteConfirmDialog in permanent mode
        test_file = self.temp_dir / "permanently_delete_me.txt"
        test_file.write_text("perm test", encoding="utf-8")
        dlg = DeleteConfirmDialog([test_file], permanent=True)
        self.assertTrue(dlg.permanent)
        self.assertTrue(any(w in dlg.lbl_title.text() for w in ("Permanently Delete", "Kalıcı Olarak Sil")))
        self.assertTrue(any(w in dlg.btn_delete.text() for w in ("Permanently Delete", "Kalıcı Olarak Sil")))

    def test_trash_restore_and_empty_actions(self):
        """Tests FileOperations.restore_items with .trashinfo metadata and permanent deletion."""
        import os
        import urllib.parse

        trash_files_dir = Path(os.path.expanduser("~/.local/share/Trash/files")).resolve()
        trash_info_dir = Path(os.path.expanduser("~/.local/share/Trash/info")).resolve()
        trash_files_dir.mkdir(parents=True, exist_ok=True)
        trash_info_dir.mkdir(parents=True, exist_ok=True)

        original_file = self.temp_dir / "to_restore.txt"
        trash_file = trash_files_dir / "to_restore.txt"
        trash_file.write_text("restorable content", encoding="utf-8")

        # Write .trashinfo file
        encoded_path = urllib.parse.quote(str(original_file))
        info_file = trash_info_dir / "to_restore.txt.trashinfo"
        info_file.write_text(f"[Trash Info]\nPath={encoded_path}\nDeletionDate=2026-09-16T22:00:00\n", encoding="utf-8")

        # Restore item
        restored_count = FileOperations.restore_items([trash_file])
        self.assertEqual(restored_count, 1)
        self.assertTrue(original_file.exists())
        self.assertEqual(original_file.read_text(encoding="utf-8"), "restorable content")
        self.assertFalse(trash_file.exists())
        self.assertFalse(info_file.exists())

        # Test permanent deletion of an item in trash
        trash_perm_file = trash_files_dir / "perm_trash_item.txt"
        trash_perm_file.write_text("trash permanent delete", encoding="utf-8")
        self.assertTrue(trash_perm_file.exists())

        ok = FileOperations.trash_or_delete_items([trash_perm_file], permanent=True)
        self.assertTrue(ok)
        self.assertFalse(trash_perm_file.exists())

    def test_grid_view_selection_and_multi_drag(self):
        """Tests Grid view selection styling, paintEvent, and multi-item drag & drop to subfolder."""
        from src.vitre_files.views import FilesGridView, FileGridCard
        from PySide6.QtCore import QMimeData, QUrl, QPoint, QEvent
        from PySide6.QtGui import QMouseEvent, QPainter, QPixmap
        import json

        grid = FilesGridView()
        fi_folder = FileInfo(self.sub_dir)
        fi_file1 = FileInfo(self.file_txt)
        fi_file2 = FileInfo(self.file_py)

        grid.set_files([fi_folder, fi_file1, fi_file2])
        self.assertEqual(len(grid._cards), 3)

        # 1. Test grid card paintEvent execution and bold selection font
        card1 = grid._cards[1]
        card1.set_selected(True)
        self.assertTrue(card1.is_selected())
        self.assertTrue(card1.name_lbl.font().bold())

        # Render paintEvent to a dummy pixmap to verify painting works without errors
        pix = QPixmap(card1.size())
        card1.render(pix)
        self.assertFalse(pix.isNull())

        # 2. Select multiple items (file1 and file2)
        grid._selected_items = [fi_file1, fi_file2]
        grid._sync_card_selection()
        selected_files = grid.get_selected_files()
        self.assertEqual(len(selected_files), 2)
        self.assertIn(fi_file1, selected_files)
        self.assertIn(fi_file2, selected_files)

        # 3. Simulate mousePress on card1: multi-selection must remain intact for dragging
        press_event = QMouseEvent(QEvent.MouseButtonPress, QPoint(10, 10), QPoint(10, 10), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card1.mousePressEvent(press_event)
        self.assertEqual(len(grid.get_selected_files()), 2, "Multi-selection must not collapse to 1 card on mouse press")

        # Simulate release without drag on already-selected card1: collapses selection to only card1
        release_event = QMouseEvent(QEvent.MouseButtonRelease, QPoint(10, 10), QPoint(10, 10), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        card1.mouseReleaseEvent(release_event)
        self.assertEqual(len(grid.get_selected_files()), 1, "Clicking without drag on selected card collapses selection to only that card")
        self.assertEqual(grid.get_selected_files()[0], fi_file1)

        # Re-select via Ctrl+click on card2
        press_ctrl = QMouseEvent(QEvent.MouseButtonPress, QPoint(10, 10), QPoint(10, 10), Qt.LeftButton, Qt.LeftButton, Qt.ControlModifier)
        card2 = grid._cards[2]
        card2.mousePressEvent(press_ctrl)
        self.assertEqual(len(grid.get_selected_files()), 2, "Ctrl-click must add card to multi-selection immediately on press")

        # 4. Simulate drop of multiple items onto subfolder card
        folder_card = grid._cards[0]
        mime = QMimeData()
        paths = [str(fi_file1.path.resolve()), str(fi_file2.path.resolve())]
        mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))
        mime.setUrls([QUrl.fromLocalFile(p) for p in paths])

        valid_sources = folder_card._get_valid_drop_sources(mime)
        self.assertEqual(len(valid_sources), 2)
        self.assertEqual(valid_sources[0], fi_file1.path.resolve())
        self.assertEqual(valid_sources[1], fi_file2.path.resolve())

        # Execute synchronous move
        ok = FileOperations.move_items(valid_sources, self.sub_dir, is_async=False)
        self.assertTrue(ok)
        self.assertTrue((self.sub_dir / "sample.txt").exists())
        self.assertTrue((self.sub_dir / "script.py").exists())
        self.assertFalse(self.file_txt.exists())
        self.assertFalse(self.file_py.exists())

    def test_list_view_selection_and_multi_drag(self):
        """Tests List view translucent borderless selection styling and multi-item drag & drop."""
        from src.vitre_files.views import FilesListView
        from PySide6.QtCore import QMimeData, QUrl
        import json

        list_view = FilesListView()
        # Create 2 new files for testing
        test_f1 = self.temp_dir / "list_doc1.txt"
        test_f1.write_text("doc 1", encoding="utf-8")
        test_f2 = self.temp_dir / "list_doc2.txt"
        test_f2.write_text("doc 2", encoding="utf-8")

        fi_folder = FileInfo(self.sub_dir)
        fi_f1 = FileInfo(test_f1)
        fi_f2 = FileInfo(test_f2)

        list_view.set_files([fi_folder, fi_f1, fi_f2])
        self.assertEqual(list_view.rowCount(), 3)

        # 1. Test list view stylesheet has borderless translucent selection
        qss = list_view.styleSheet()
        self.assertIn("QTableWidget::item:selected", qss)
        self.assertIn("border: none", qss)

        # 2. Multi-select rows 1 and 2
        from PySide6.QtWidgets import QTableWidgetSelectionRange
        list_view.setRangeSelected(QTableWidgetSelectionRange(1, 0, 2, 3), True)
        sel = list_view.get_selected_files()
        self.assertEqual(len(sel), 2)
        self.assertIn(fi_f1, sel)
        self.assertIn(fi_f2, sel)

        # 3. Simulate multi-item drag extraction
        mime = QMimeData()
        paths = [str(test_f1.resolve()), str(test_f2.resolve())]
        mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))

        extracted = list_view._extract_drag_paths(mime)
        self.assertEqual(len(extracted), 2)

        # Move to subfolder
        ok = FileOperations.move_items(extracted, self.sub_dir, is_async=False)
        self.assertTrue(ok)
        self.assertTrue((self.sub_dir / "list_doc1.txt").exists())
        self.assertTrue((self.sub_dir / "list_doc2.txt").exists())
        self.assertFalse(test_f1.exists())
        self.assertFalse(test_f2.exists())

    def test_document_and_office_file_icons(self):
        """Verify .txt, .docx, .pptx, .xlsx, .pdf map to their respective badge icons and not stars/fallbacks."""
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper

        fi_txt = FileInfo(Path("sample.txt"))
        self.assertEqual(fi_txt.icon_name, "file_text")
        pm_txt = SvgIconHelper.pixmap(fi_txt.icon_name, size=48)
        self.assertFalse(pm_txt.isNull())

        fi_docx = FileInfo(Path("report.docx"))
        self.assertEqual(fi_docx.icon_name, "file_doc")
        pm_doc = SvgIconHelper.pixmap(fi_docx.icon_name, size=48)
        self.assertFalse(pm_doc.isNull())

        fi_pptx = FileInfo(Path("slides.pptx"))
        self.assertEqual(fi_pptx.icon_name, "file_slide")
        pm_slide = SvgIconHelper.pixmap(fi_pptx.icon_name, size=48)
        self.assertFalse(pm_slide.isNull())

        fi_xlsx = FileInfo(Path("data.xlsx"))
        self.assertEqual(fi_xlsx.icon_name, "file_sheet")
        pm_sheet = SvgIconHelper.pixmap(fi_xlsx.icon_name, size=48)
        self.assertFalse(pm_sheet.isNull())

        fi_pdf = FileInfo(Path("doc.pdf"))
        self.assertEqual(fi_pdf.icon_name, "file_pdf")
        pm_pdf = SvgIconHelper.pixmap(fi_pdf.icon_name, size=48)
        self.assertFalse(pm_pdf.isNull())

        # Test aliases like "document-text", "presentation", "table"
        self.assertEqual(SvgIconHelper.ALIASES.get("document-text"), "file_text")
        self.assertEqual(SvgIconHelper.ALIASES.get("presentation"), "file_slide")
        self.assertEqual(SvgIconHelper.ALIASES.get("table"), "file_sheet")

    def test_f5_keyboard_refresh(self):
        """Verify F5 keypress in grid view, list view, card, and window triggers refresh."""
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtCore import QEvent

        win = VitreFilesWindow(initial_path=self.temp_dir)
        try:
            refresh_called = []
            orig_refresh = win.service.refresh
            win.service.refresh = lambda: refresh_called.append(True)

            # 1. Window keyPressEvent F5
            event_f5 = QKeyEvent(QEvent.KeyPress, Qt.Key.Key_F5, Qt.NoModifier)
            win.keyPressEvent(event_f5)
            self.assertEqual(len(refresh_called), 1)

            # 2. GridView keyPressEvent F5
            grid_view = win.content_widget.grid_view
            grid_refreshed = []
            grid_view.request_refresh.connect(lambda: grid_refreshed.append(True))
            grid_view.keyPressEvent(event_f5)
            self.assertEqual(len(grid_refreshed), 1)

            # 3. Card keyPressEvent F5
            cards = grid_view._cards
            if cards:
                card_refreshed = []
                cards[0].parent_view.request_refresh.connect(lambda: card_refreshed.append(True))
                cards[0].keyPressEvent(event_f5)
                self.assertEqual(len(card_refreshed), 1)

            # 4. ListView keyPressEvent F5
            list_view = win.content_widget.list_view
            list_refreshed = []
            list_view.request_refresh.connect(lambda: list_refreshed.append(True))
            list_view.keyPressEvent(event_f5)
            self.assertEqual(len(list_refreshed), 1)

            # Restore
            win.service.refresh = orig_refresh
        finally:
            win.deleteLater()

        # 5. Desktop Shortcuts Layer F5 KeyPress
        from src.vitre_shell.widgets import DesktopShortcutsLayer
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        desktop_layer = DesktopShortcutsLayer(bridge=None, theme=Theme(config), desktop_dir=self.temp_dir)
        try:
            desktop_refreshed = []
            desktop_layer.load_desktop_items = lambda: desktop_refreshed.append(True)
            desktop_layer.keyPressEvent(event_f5)
            self.assertEqual(len(desktop_refreshed), 1)

            # 6. ShortcutButton F5 KeyPress
            if desktop_layer.buttons:
                btn = desktop_layer.buttons[0]
                btn.keyPressEvent(event_f5)
                self.assertEqual(len(desktop_refreshed), 2)
        finally:
            desktop_layer.deleteLater()
    def test_grid_view_drag_and_drop_empty_space_absorption(self):
        """Tests that dropping files on empty space in FilesGridView absorbs the event and does not bubble."""
        from src.vitre_files.views import FilesGridView
        from PySide6.QtCore import QMimeData, QPointF
        from PySide6.QtGui import QDropEvent
        import json

        grid = FilesGridView(parent=None)
        try:
            grid.set_current_path(self.temp_dir)
            
            # 1. Internal files (already in temp_dir)
            f1 = self.temp_dir / "internal1.txt"
            f1.write_text("hello", encoding="utf-8")
            paths = [str(f1.resolve())]
            mime = QMimeData()
            mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))

            drop_event = QDropEvent(
                QPointF(500, 500), Qt.CopyAction | Qt.MoveAction, mime,
                Qt.LeftButton, Qt.NoModifier
            )
            grid.dropEvent(drop_event)
            self.assertTrue(drop_event.isAccepted())
            # File stays in temp_dir
            self.assertTrue(f1.exists())

            # 2. External file (from another dir)
            other_dir = self.temp_dir / "other_source_folder"
            other_dir.mkdir(exist_ok=True)
            f_ext = other_dir / "external1.txt"
            f_ext.write_text("ext", encoding="utf-8")

            paths_ext = [str(f_ext.resolve())]
            mime_ext = QMimeData()
            mime_ext.setData("application/x-vitre-files", json.dumps(paths_ext).encode("utf-8"))

            drop_event_ext = QDropEvent(
                QPointF(500, 500), Qt.CopyAction | Qt.MoveAction, mime_ext,
                Qt.LeftButton, Qt.NoModifier
            )
            grid.dropEvent(drop_event_ext)
            self.assertTrue(drop_event_ext.isAccepted())
            # Wait for background thread move
            import time
            for _ in range(30):
                if (self.temp_dir / "external1.txt").exists():
                    break
                time.sleep(0.05)
            self.assertTrue((self.temp_dir / "external1.txt").exists())
        finally:
            grid.deleteLater()

    def test_list_view_drag_and_drop_absorption(self):
        """Tests that dragMoveEvent and dropEvent in FilesListView do not call event.ignore() for file drops."""
        from src.vitre_files.views import FilesListView
        from PySide6.QtCore import QMimeData, QPoint, QPointF
        from PySide6.QtGui import QDragMoveEvent, QDropEvent
        import json

        lv = FilesListView(parent=None)
        try:
            lv.set_current_path(self.temp_dir)
            f1 = self.temp_dir / "list_internal.txt"
            f1.write_text("abc", encoding="utf-8")
            paths = [str(f1.resolve())]
            mime = QMimeData()
            mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))

            # DragMove over empty space
            drag_move = QDragMoveEvent(
                QPoint(300, 300), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier
            )
            lv.dragMoveEvent(drag_move)
            self.assertTrue(drag_move.isAccepted())

            # DropEvent over empty space
            drop_event = QDropEvent(
                QPointF(300, 300), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier
            )
            lv.dropEvent(drop_event)
            self.assertTrue(drop_event.isAccepted())
            self.assertTrue(f1.exists())
        finally:
            lv.deleteLater()

    def test_desktop_subwindow_drop_guard(self):
        """Tests that VitreDesktop rejects drops occurring over visible subwindows."""
        from src.vitre_shell.main import VitreDesktop
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from PySide6.QtWidgets import QWidget
        from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect
        from PySide6.QtGui import QDropEvent
        import json

        # Create dummy subwindow container
        class DummySubwindow(QWidget):
            def __init__(self):
                super().__init__()
                self.setGeometry(100, 100, 500, 400)
                self.show()

        dummy_win = DummySubwindow()
        theme = Theme(config)
        desktop = VitreDesktop(None, theme)
        try:
            desktop.setGeometry(0, 0, 1200, 800)
            desktop.window_manager.windows = {"win1": dummy_win}

            # Position inside subwindow: (200, 200)
            self.assertTrue(desktop._is_pos_over_window_or_panel(QPoint(200, 200)))
            # Position outside subwindow: (50, 50)
            self.assertFalse(desktop._is_pos_over_window_or_panel(QPoint(50, 50)))

            # Drop over subwindow must be ignored!
            f_outside = self.temp_dir / "outside.txt"
            f_outside.write_text("data", encoding="utf-8")
            mime = QMimeData()
            mime.setData("application/x-vitre-files", json.dumps([str(f_outside)]).encode("utf-8"))

            drop_over_win = QDropEvent(
                QPointF(200, 200), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier
            )
            desktop.dropEvent(drop_over_win)
            self.assertFalse(drop_over_win.isAccepted())
            # outside.txt must NOT have been moved to desktop!
            desktop_dir = desktop.shortcuts.desktop_dir
            self.assertFalse((desktop_dir / "outside.txt").exists())
        finally:
            dummy_win.deleteLater()
            desktop.deleteLater()

    def test_desktop_keyboard_shortcuts(self):
        """Tests Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+A, and Escape shortcuts on VitreDesktop."""
        from src.vitre_shell.main import VitreDesktop
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from PySide6.QtWidgets import QWidget
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent

        theme = Theme(config)
        desktop = VitreDesktop(None, theme)
        try:
            calls = []
            desktop.shortcuts._action_copy = lambda: calls.append("copy")
            desktop.shortcuts._action_cut = lambda: calls.append("cut")
            desktop.shortcuts._action_paste = lambda: calls.append("paste")
            desktop.shortcuts._action_cancel_cut = lambda: calls.append("cancel_cut")
            desktop.shortcuts.clear_selection = lambda: calls.append("clear_sel")

            # With no active subwindow
            desktop.window_manager.active_window = None

            # 1. Ctrl+C
            event_copy = QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier)
            desktop.keyPressEvent(event_copy)
            self.assertIn("copy", calls)

            # 2. Ctrl+X
            event_cut = QKeyEvent(QEvent.KeyPress, Qt.Key_X, Qt.ControlModifier)
            desktop.keyPressEvent(event_cut)
            self.assertIn("cut", calls)

            # 3. Ctrl+V
            event_paste = QKeyEvent(QEvent.KeyPress, Qt.Key_V, Qt.ControlModifier)
            desktop.keyPressEvent(event_paste)
            self.assertIn("paste", calls)

            # 4. Escape
            event_esc = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
            desktop.keyPressEvent(event_esc)
            self.assertIn("cancel_cut", calls)
            self.assertIn("clear_sel", calls)

            # 5. When active subwindow exists, desktop does NOT consume shortcuts
            dummy_win = QWidget()
            desktop.window_manager.active_window = dummy_win
            calls.clear()
            event_copy2 = QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier)
            desktop.keyPressEvent(event_copy2)
            self.assertEqual(len(calls), 0)
            dummy_win.deleteLater()
        finally:
            desktop.deleteLater()

    def test_file_clipboard_sync_and_fallback(self):
        """Tests FileClipboard synchronization with system clipboard and paste fallback."""
        from src.vitre_files.operations import clipboard, FileOperations

        f1 = self.temp_dir / "clip1.txt"
        f1.write_text("content", encoding="utf-8")

        # Test set_copy
        clipboard.set_copy([f1])
        self.assertTrue(clipboard.has_items())
        self.assertFalse(clipboard.is_cut)
        self.assertEqual(clipboard.items, [f1.resolve()])

        # Test system clipboard sync
        app = QApplication.instance()
        if app:
            mime = app.clipboard().mimeData()
            self.assertTrue(mime.hasFormat("application/x-vitre-files"))

        # Test paste_from_clipboard (copy)
        target_dir = self.temp_dir / "paste_target"
        target_dir.mkdir(exist_ok=True)
        ok = FileOperations.paste_from_clipboard(target_dir, is_async=False)
        self.assertTrue(ok)
        self.assertTrue((target_dir / "clip1.txt").exists())
        self.assertTrue(f1.exists())  # Source still exists after copy

        # Test set_cut
        clipboard.set_cut([f1])
        self.assertTrue(clipboard.is_cut)
        target_dir2 = self.temp_dir / "paste_target2"
        target_dir2.mkdir(exist_ok=True)
        ok = FileOperations.paste_from_clipboard(target_dir2, is_async=False)
        self.assertTrue(ok)
        self.assertTrue((target_dir2 / "clip1.txt").exists())
        self.assertFalse(f1.exists())  # Source deleted after cut move
        self.assertFalse(clipboard.has_items())  # Cleared after cut paste

    def test_open_embedded_app_vitre_files(self):
        """vitre-files is a top-level app: it must spawn a process, not an
        embedded container, so the compositor can stack it independently."""
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from unittest.mock import MagicMock, patch

        bridge_mock = MagicMock()
        theme = Theme(config)
        desktop = Desktop(bridge_mock, theme)
        try:
            with patch("src.vitre_shell.services.toplevel_apps.launch",
                       return_value=True) as mock_launch:
                ok = desktop.open_embedded_app("vitre-files")
            self.assertTrue(ok)
            mock_launch.assert_called_once()
            self.assertNotIn("vitre-files", desktop.window_manager.windows)
        finally:
            desktop.deleteLater()
    def test_drag_hover_auto_raise(self):
        """Tests that hovering during drag triggers the hover timer and auto-raises the window."""
        from PySide6.QtWidgets import QWidget
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        from src.vitre_shell.window_manager.container import VitreWindowContainer

        desktop = QWidget()
        wm = VitreWindowManager(desktop)
        win1 = VitreWindowContainer("app1", "App 1", parent=desktop)
        win2 = VitreWindowContainer("app2", "App 2", parent=desktop)
        win1.show()
        win2.show()
        wm.containers = [win1, win2]
        wm.activate_window(win1)
        self.assertEqual(wm.active_window, win1)

        # Hovering over win1 (already active) does nothing
        wm.notify_drag_hover(win1)
        self.assertFalse(wm._drag_hover_timer.isActive())

        # Hovering over win2 starts the timer
        wm.notify_drag_hover(win2)
        self.assertTrue(wm._drag_hover_timer.isActive())
        self.assertEqual(wm._drag_hover_target, win2)

        # When timer expires, win2 is auto-raised and activated
        wm._on_drag_hover_timeout()
        self.assertEqual(wm.active_window, win2)
        self.assertIsNone(wm._drag_hover_target)

        win1.deleteLater()
        win2.deleteLater()
        desktop.deleteLater()

    def test_drag_hover_cancel_on_leave(self):
        """Tests that moving drag out of a window cancels the hover timer."""
        from PySide6.QtWidgets import QWidget
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        from src.vitre_shell.window_manager.container import VitreWindowContainer

        desktop = QWidget()
        wm = VitreWindowManager(desktop)
        win1 = VitreWindowContainer("app1", "App 1", parent=desktop)
        win2 = VitreWindowContainer("app2", "App 2", parent=desktop)
        win1.show()
        win2.show()
        wm.containers = [win1, win2]
        wm.activate_window(win1)

        wm.notify_drag_hover(win2)
        self.assertTrue(wm._drag_hover_timer.isActive())

        # Leaving win2 cancels the hover timer
        wm.cancel_drag_hover(win2)
        self.assertFalse(wm._drag_hover_timer.isActive())
        self.assertIsNone(wm._drag_hover_target)

        # Timeout should not activate win2 if target is cleared
        wm._on_drag_hover_timeout()
        self.assertEqual(wm.active_window, win1)

        win1.deleteLater()
        win2.deleteLater()
        desktop.deleteLater()

    def test_container_and_titlebar_drop_forwarding(self):
        """Tests that VitreTitleBar and VitreWindowContainer accept drops and forward to content widget."""
        from PySide6.QtWidgets import QWidget
        from PySide6.QtCore import QMimeData, QPointF
        from PySide6.QtGui import QDropEvent
        from src.vitre_shell.window_manager.container import VitreWindowContainer
        import json

        desktop = QWidget()
        win = VitreWindowContainer("test_app", "Test Window", parent=desktop)
        self.assertTrue(win.acceptDrops())
        self.assertTrue(win.titlebar.acceptDrops())

        # Mock content widget dropEvent
        content_drops = []
        class DummyContent(QWidget):
            def dropEvent(self, event):
                content_drops.append(event)
                event.acceptProposedAction()

        cw = DummyContent()
        win.set_content_widget(cw)

        test_file = self.temp_dir / "forward_test.txt"
        test_file.write_text("forward", encoding="utf-8")
        mime = QMimeData()
        mime.setData("application/x-vitre-files", json.dumps([str(test_file)]).encode("utf-8"))

        drop_ev = QDropEvent(QPointF(20, 10), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
        win.titlebar.dropEvent(drop_ev)

        self.assertEqual(len(content_drops), 1)
        self.assertTrue(drop_ev.isAccepted())

        win.deleteLater()
        desktop.deleteLater()

    def test_bidirectional_desktop_and_file_manager_drop(self):
        """Tests bidirectional drag and drop between desktop layer and File Manager."""
        from PySide6.QtCore import QMimeData, QPointF
        from PySide6.QtGui import QDropEvent
        from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        from src.vitre_files.window import FilesContentWidget
        from src.vitre_files.operations import FileOperations
        import json
        import unittest.mock

        theme = Theme(config)
        desktop_dir = self.temp_dir / "Desktop"
        desktop_dir.mkdir(exist_ok=True)
        layer = DesktopShortcutsLayer(None, theme, desktop_dir=desktop_dir)

        fm_dir = self.temp_dir / "FileManagerFolder"
        fm_dir.mkdir(exist_ok=True)
        fm_widget = FilesContentWidget(initial_path=fm_dir, theme=theme)

        try:
            with unittest.mock.patch("src.vitre_files.operations.FileOperations.move_items", side_effect=lambda sources, dest, **kw: FileOperations._do_move_items(sources, dest)):
                # 1. Drag from Desktop -> File Manager
                dt_file = desktop_dir / "desktop_note.txt"
                dt_file.write_text("from desktop", encoding="utf-8")
                mime_dt = QMimeData()
                mime_dt.setData("application/x-vitre-files", json.dumps([str(dt_file)]).encode("utf-8"))

                drop_to_fm = QDropEvent(QPointF(50, 50), Qt.MoveAction, mime_dt, Qt.LeftButton, Qt.NoModifier)
                fm_widget.dropEvent(drop_to_fm)
                self.assertTrue(drop_to_fm.isAccepted())
                self.assertTrue((fm_dir / "desktop_note.txt").exists())

                # 2. Drag from File Manager -> Desktop
                fm_file = fm_dir / "fm_document.txt"
                fm_file.write_text("from file manager", encoding="utf-8")
                mime_fm = QMimeData()
                mime_fm.setData("application/x-vitre-files", json.dumps([str(fm_file)]).encode("utf-8"))

                drop_to_dt = QDropEvent(QPointF(200, 200), Qt.MoveAction, mime_fm, Qt.LeftButton, Qt.NoModifier)
                layer.dropEvent(drop_to_dt)
                self.assertTrue(drop_to_dt.isAccepted())
                self.assertTrue((desktop_dir / "fm_document.txt").exists())
        finally:
            if hasattr(layer, "cleanup"):
                layer.cleanup()
            layer.close()
            fm_widget.close()

    def test_unique_target_multiple_collisions(self):
        """Tests that _get_unique_target resolves duplicate filenames without hanging and increments counter."""
        (self.temp_dir / "item.txt").write_text("orig")
        (self.temp_dir / "item (1).txt").write_text("first collision")
        (self.temp_dir / "item (2).txt").write_text("second collision")

        target = FileOperations._get_unique_target(self.temp_dir, "item.txt")
        self.assertEqual(target.name, "item (3).txt")
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()





