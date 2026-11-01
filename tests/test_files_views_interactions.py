# -*- coding: utf-8 -*-
"""
Test Suite: Vitre Files UI Interactions & Regressions
Validates:
1. Tabs integrated into VitreHeaderBar (matching Terminal architecture).
2. Tab width and title capacity.
3. Sidebar uses VitreScrollBar.
4. Double click on folder navigates into directory (set_path / navigate_to).
5. List view single-click and Ctrl-click selection mechanics.
6. Removal of empty toolbar settings button.
"""

import sys
import unittest
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent

from src.vitre_ui.controls.scrollbar import VitreScrollBar
from src.vitre_files.window import VitreFilesWindow
from src.vitre_files.core.services import FileSystemService, FileInfo
from src.vitre_files.layouts.file_views import FilesListView
from src.vitre_files.layouts.sidebar import PlacesSidebar
from src.vitre_files.layouts.toolbar import FilesToolbar


class TestFilesViewsInteractions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root_path = Path(self.tmp_dir.name).resolve()
        self.sub_folder = self.root_path / "SubFolder"
        self.sub_folder.mkdir()
        self.test_file = self.root_path / "doc.txt"
        self.test_file.write_text("hello", encoding="utf-8")

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_window_tabs_integrated_in_headerbar(self):
        """Tabs must be embedded directly in the VitreHeaderBar center slot."""
        win = VitreFilesWindow(initial_path=self.root_path)
        self.assertFalse(win.header_bar.title_lbl.isVisible())
        self.assertIsNotNone(win.tab_bar)
        self.assertEqual(win.tab_bar.count(), 1)
        self.assertEqual(win.header_bar.center_layout.count(), 1)

        # Tab width check
        tab_item = win.tab_bar._tabs[0]
        self.assertGreaterEqual(tab_item.minimumWidth(), 160)
        self.assertGreaterEqual(tab_item.maximumWidth(), 240)

        # Test settings transition
        win.content_widget.show_settings()
        self.assertEqual(win.header_bar.center_layout.count(), 0)
        win.content_widget.show_browser()
        self.assertEqual(win.header_bar.center_layout.count(), 1)
        win.deleteLater()

    def test_sidebar_uses_vitre_scrollbar(self):
        """Sidebar scroll area must use custom VitreScrollBar."""
        sidebar = PlacesSidebar()
        self.assertIsInstance(sidebar.scroll.verticalScrollBar(), VitreScrollBar)
        sidebar.deleteLater()

    def test_grid_view_uses_vitre_scrollbar(self):
        """FilesGridView must use custom VitreScrollBar."""
        from src.vitre_files.layouts.file_views import FilesGridView
        grid = FilesGridView()
        self.assertIsInstance(grid.verticalScrollBar(), VitreScrollBar)
        grid.deleteLater()

    def test_list_view_uses_vitre_scrollbar(self):
        """FilesListView must use custom VitreScrollBar for both orientations."""
        from src.vitre_files.layouts.file_views import FilesListView
        lv = FilesListView()
        self.assertIsInstance(lv.verticalScrollBar(), VitreScrollBar)
        self.assertIsInstance(lv.horizontalScrollBar(), VitreScrollBar)
        lv.deleteLater()

    def test_settings_view_uses_vitre_scrollbar(self):
        """FilesSettingsView scroll area must use custom VitreScrollBar."""
        from src.vitre_files.views.settings_view import FilesSettingsView
        sv = FilesSettingsView()
        self.assertIsInstance(sv.scroll_area.verticalScrollBar(), VitreScrollBar)
        sv.deleteLater()

    def test_folder_double_click_navigation(self):
        """Opening a folder must call set_path / navigate_to without error."""
        service = FileSystemService(initial_path=self.root_path)
        self.assertTrue(hasattr(service, "set_path"))
        ok = service.set_path(self.sub_folder)
        self.assertTrue(ok)
        self.assertEqual(service.current_path.resolve(), self.sub_folder.resolve())

        # Test through FilesMainView _on_item_opened
        win = VitreFilesWindow(initial_path=self.root_path)
        mv = win.content_widget
        fi_folder = FileInfo(self.sub_folder)
        mv._on_item_opened(fi_folder)
        self.assertEqual(mv.service.current_path.resolve(), self.sub_folder.resolve())
        win.deleteLater()

    def test_list_view_single_and_ctrl_selection(self):
        """List view must cleanly select row on single click and toggle row on Ctrl-click."""
        lv = FilesListView()
        lv.resize(800, 600)
        files = [
            FileInfo(self.root_path / "f0.txt"),
            FileInfo(self.root_path / "f1.txt"),
            FileInfo(self.root_path / "f2.txt"),
        ]
        lv.set_files(files, self.root_path)

        # Click on row 1 at far-right x=700
        y1 = lv.visualItemRect(lv.item(1, 0)).center().y()
        ev1 = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(700, y1), QPoint(700, y1), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        lv.viewportEvent(ev1)
        selected = lv.get_selected_files()
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0].name, "f1.txt")

        # Ctrl+click on row 0 to add to selection
        y0 = lv.visualItemRect(lv.item(0, 0)).center().y()
        ev2 = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(700, y0), QPoint(700, y0), Qt.LeftButton, Qt.LeftButton, Qt.ControlModifier)
        lv.viewportEvent(ev2)
        selected = [fi.name for fi in lv.get_selected_files()]
        self.assertIn("f0.txt", selected)
        self.assertIn("f1.txt", selected)
        self.assertEqual(len(selected), 2)

        # Ctrl+click on row 1 to toggle it off
        ev3 = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(700, y1), QPoint(700, y1), Qt.LeftButton, Qt.LeftButton, Qt.ControlModifier)
        lv.viewportEvent(ev3)
        selected = [fi.name for fi in lv.get_selected_files()]
        self.assertEqual(selected, ["f0.txt"])
        lv.deleteLater()

    def test_toolbar_empty_settings_button_removed(self):
        """Empty non-functional settings button must be absent from toolbar."""
        toolbar = FilesToolbar()
        self.assertFalse(hasattr(toolbar, "btn_settings"))
        toolbar.deleteLater()

    def test_list_view_full_row_hover(self):
        """List view must apply hover styling across all columns for the hovered row."""
        from PySide6.QtGui import QImage
        lv = FilesListView()
        lv.resize(800, 600)
        files = [
            FileInfo(self.root_path / "f0.txt"),
            FileInfo(self.root_path / "f1.txt"),
            FileInfo(self.root_path / "f2.txt"),
        ]
        lv.set_files(files, self.root_path)

        # Move mouse over row 1
        y1 = lv.visualItemRect(lv.item(1, 0)).center().y()
        ev_move = QMouseEvent(QMouseEvent.Type.MouseMove, QPoint(150, y1), QPoint(150, y1), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
        lv.mouseMoveEvent(ev_move)
        self.assertEqual(lv._hover_row, 1)

        # Render viewport and verify hover color on all columns (0 to 3)
        img = QImage(800, 600, QImage.Format_ARGB32)
        img.fill(0)
        lv.viewport().render(img)

        for c in range(lv.columnCount()):
            cx = lv.columnViewportPosition(c) + lv.columnWidth(c) // 2
            pixel = img.pixelColor(cx, y1)
            self.assertGreater(pixel.alpha(), 0, f"Column {c} at x={cx} must be highlighted")

        # Leave event must clear hover row
        ev_leave = QEvent(QEvent.Type.Leave)
        lv.leaveEvent(ev_leave)
        self.assertEqual(lv._hover_row, -1)
        lv.deleteLater()

    def test_window_administrator_badge(self):
        """VitreFilesWindow must display an Administrator badge when running as admin."""
        from src.vitre_files.window import VitreFilesWindow
        from src.vitre_shell.core.i18n import _

        # Running as admin: badge present and added to header left layout
        win_admin = VitreFilesWindow(initial_path=self.root_path, as_admin=True)
        self.assertTrue(win_admin.is_admin)
        self.assertIsNotNone(win_admin.admin_badge)
        self.assertEqual(win_admin.admin_badge.text(), _("Administrator"))
        self.assertGreaterEqual(win_admin.header_bar.left_layout.indexOf(win_admin.admin_badge), 0)

        # Window title should mention Administrator
        win_admin._on_path_changed(self.root_path)
        self.assertIn(_("Administrator"), win_admin.windowTitle())
        win_admin.deleteLater()

        # Normal user: badge absent
        win_user = VitreFilesWindow(initial_path=self.root_path, as_admin=False)
        self.assertFalse(win_user.is_admin)
        self.assertIsNone(win_user.admin_badge)
        win_user.deleteLater()

    def test_toolbar_options_menu_settings_action(self):
        """Options menu must include Settings (Ctrl+,) and toggle settings view."""
        from src.vitre_shell.core.i18n import _
        win = VitreFilesWindow(initial_path=self.root_path)
        mv = win.content_widget
        self.assertFalse(mv.is_settings_open())

        # Emitting toolbar.settings_requested toggles settings
        win.content_widget.toolbar.settings_requested.emit()
        self.assertTrue(mv.is_settings_open())
        win.content_widget.toolbar.settings_requested.emit()
        self.assertFalse(mv.is_settings_open())
        win.deleteLater()

    def test_tab_bar_and_window_context_menu_app_integration(self):
        """Right-clicking tab bar empty space delegates to standard window context menu without double-trigger."""
        from unittest.mock import MagicMock
        from PySide6.QtGui import QContextMenuEvent, QMouseEvent

        win = VitreFilesWindow(initial_path=self.root_path)
        tb = win.tab_bar
        calls = []
        win.show_window_context_menu = lambda gp: calls.append(gp)

        # Mouse press should not open menu directly
        press = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(100, 20), Qt.RightButton, Qt.RightButton, Qt.NoModifier)
        tb.mousePressEvent(press)
        self.assertEqual(len(calls), 0)

        # ContextMenuEvent triggers standard window context menu exactly once
        ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(100, 20), QPoint(200, 200))
        tb.contextMenuEvent(ev)
        self.assertEqual(len(calls), 1)

        # Settings view suppresses context menu
        win.content_widget.show_settings()
        mock_ctx = MagicMock()
        win.content_widget.show_context_menu = mock_ctx
        ev_settings = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(50, 50), QPoint(150, 150))
        win.content_widget.settings_view.contextMenuEvent(ev_settings)
        self.assertEqual(mock_ctx.call_count, 0)

        win.deleteLater()

    def test_drag_and_drop_into_subfolder_grid_and_list(self):
        """Dragging files over subfolders in grid and list view must highlight and accept move."""
        from PySide6.QtCore import QMimeData, QUrl
        import json
        from src.vitre_files.core.services import FileInfo
        from src.vitre_files.layouts.file_views import FilesGridView, FilesListView

        # 1. Grid View
        gv = FilesGridView()
        files = [FileInfo(self.sub_folder), FileInfo(self.test_file)]
        gv.set_files(files, self.root_path)

        mime = QMimeData()
        mime.setData("application/x-vitre-files", json.dumps([str(self.test_file)]).encode("utf-8"))
        mime.setUrls([QUrl.fromLocalFile(str(self.test_file))])

        sub_card = next(c for c in gv._cards if c.file_info.path == self.sub_folder)
        self.assertTrue(sub_card.file_info.is_dir)
        self.assertTrue(sub_card._can_accept_drop(mime))

        # 2. List View
        lv = FilesListView()
        lv.set_files(files, self.root_path)
        sub_row = next(r for r in range(lv.rowCount()) if lv.item(r, 0).data(Qt.UserRole).path == self.sub_folder)

        # Dragging over subfolder row sets _drop_target_row
        from PySide6.QtGui import QDragMoveEvent
        from PySide6.QtCore import QPointF
        y_sub = lv.visualItemRect(lv.item(sub_row, 0)).center().y()
        drag_ev = QDragMoveEvent(QPoint(100, y_sub), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
        lv.dragMoveEvent(drag_ev)
        self.assertEqual(lv._drop_target_row, sub_row)

        gv.deleteLater()
        lv.deleteLater()

    def test_interactive_card_movement_and_snapback_in_grid(self):
        """Card must physically move across screen when dragged, and snap back on non-folder release."""
        from PySide6.QtGui import QMouseEvent
        from src.vitre_files.layouts.file_views import FilesGridView

        gv = FilesGridView()
        gv.resize(600, 400)
        files = [FileInfo(self.sub_folder), FileInfo(self.test_file)]
        gv.set_files(files, self.root_path)
        gv.show()

        card_file = next(c for c in gv._cards if c.file_info.path == self.test_file)
        card_sub = next(c for c in gv._cards if c.file_info.path == self.sub_folder)
        orig_pos = card_file.pos()

        # 1. Mouse press on file card
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(20, 20), QPoint(100, 100), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card_file.mousePressEvent(press_ev)
        self.assertFalse(card_file._is_dragging_item)

        # 2. Mouse move past drag threshold -> card moves
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPoint(120, 120), QPoint(200, 200), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card_file.mouseMoveEvent(move_ev)
        self.assertTrue(card_file._is_dragging_item)
        self.assertTrue(card_file.property("dragging"))
        self.assertNotEqual(card_file.pos(), orig_pos)

        # 3. Mouse release on empty space -> card snaps back to orig_pos
        rel_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPoint(120, 120), QPoint(200, 200), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        card_file.mouseReleaseEvent(rel_ev)
        self.assertFalse(card_file._is_dragging_item)
        self.assertEqual(card_file.pos(), orig_pos)

        # 4. Drag over folder card and drop -> moves item into folder
        card_file.mousePressEvent(press_ev)
        # Move directly over subfolder card center
        sub_center_global = card_sub.mapToGlobal(card_sub.rect().center())
        sub_center_local = card_file.mapFromGlobal(sub_center_global)
        move_to_sub = QMouseEvent(QMouseEvent.Type.MouseMove, sub_center_local, sub_center_global, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card_file.mouseMoveEvent(move_to_sub)
        self.assertTrue(card_sub.property("drag_over"))

        # Release to drop into folder
        rel_to_sub = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, sub_center_local, sub_center_global, Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        card_file.mouseReleaseEvent(rel_to_sub)
        self.assertFalse(card_sub.property("drag_over"))
        self.assertTrue((self.sub_folder / self.test_file.name).exists())

        gv.deleteLater()

    def test_interactive_list_view_drag_ghost_and_drop(self):
        """List view must display floating drag ghost when row is dragged, highlight target row, and drop."""
        from PySide6.QtGui import QMouseEvent
        from src.vitre_files.layouts.file_views import FilesListView

        # Create a second test file
        test_file2 = self.root_path / "doc2.txt"
        test_file2.write_text("world", encoding="utf-8")

        lv = FilesListView()
        lv.resize(800, 600)
        files = [FileInfo(self.sub_folder), FileInfo(test_file2)]
        lv.set_files(files, self.root_path)
        lv.show()

        file_row = next(r for r in range(lv.rowCount()) if lv.item(r, 0).data(Qt.UserRole).path == test_file2)
        sub_row = next(r for r in range(lv.rowCount()) if lv.item(r, 0).data(Qt.UserRole).path == self.sub_folder)

        # Press on file row
        p_pt = lv.visualItemRect(lv.item(file_row, 0)).center()
        p_gpos = lv.viewport().mapToGlobal(p_pt)
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, p_pt, p_gpos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        lv.mousePressEvent(press_ev)

        # Move to trigger drag -> ghost is created
        m_pt = p_pt + QPoint(40, 20)
        m_gpos = lv.viewport().mapToGlobal(m_pt)
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, m_pt, m_gpos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        lv.mouseMoveEvent(move_ev)
        self.assertTrue(lv._is_dragging_item)
        self.assertIsNotNone(lv._drag_ghost)
        self.assertTrue(lv._drag_ghost.isVisible())

        # Move over folder row
        sub_pt = lv.visualItemRect(lv.item(sub_row, 0)).center()
        sub_gpos = lv.viewport().mapToGlobal(sub_pt)
        move_sub = QMouseEvent(QMouseEvent.Type.MouseMove, sub_pt, sub_gpos, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        lv.mouseMoveEvent(move_sub)
        self.assertEqual(lv._drop_target_row, sub_row)

        # Drop onto folder row
        rel_sub = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, sub_pt, sub_gpos, Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        lv.mouseReleaseEvent(rel_sub)
        self.assertFalse(lv._is_dragging_item)
        self.assertIsNone(lv._drag_ghost)
        self.assertTrue((self.sub_folder / test_file2.name).exists())

        lv.deleteLater()

    def test_drag_outside_window_and_focus_loss_resets_card(self):
        """Dragging a card outside or losing focus must cleanly snap back and not get stuck."""
        from PySide6.QtGui import QMouseEvent, QFocusEvent
        from PySide6.QtCore import QEvent
        from src.vitre_files.layouts.file_views import FilesGridView

        gv = FilesGridView()
        gv.resize(600, 400)
        files = [FileInfo(self.sub_folder), FileInfo(self.test_file)]
        gv.set_files(files, self.root_path)
        gv.show()

        card_file = next(c for c in gv._cards if c.file_info.path == self.test_file)
        orig_pos = card_file.pos()

        # 1. Press and start dragging
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(20, 20), QPoint(100, 100), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card_file.mousePressEvent(press_ev)
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, QPoint(150, 150), QPoint(250, 250), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        card_file.mouseMoveEvent(move_ev)
        self.assertTrue(card_file._is_dragging_item)
        self.assertNotEqual(card_file.pos(), orig_pos)

        # 2. Simulate focus loss / window deactivation while dragging
        focus_ev = QFocusEvent(QEvent.Type.FocusOut)
        card_file.focusOutEvent(focus_ev)

        # Must have snapped back immediately
        self.assertFalse(card_file._is_dragging_item)
        self.assertFalse(card_file.property("dragging"))
        self.assertEqual(card_file.pos(), orig_pos)

        # 3. Simulate dragging and mouse button released outside (buttons == 0)
        card_file.mousePressEvent(press_ev)
        card_file.mouseMoveEvent(move_ev)
        self.assertTrue(card_file._is_dragging_item)

        # Mouse move without left button (e.g. released outside and moved back)
        no_btn_move = QMouseEvent(QMouseEvent.Type.MouseMove, QPoint(180, 180), QPoint(280, 280), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
        card_file.mouseMoveEvent(no_btn_move)
        self.assertFalse(card_file._is_dragging_item)
        self.assertEqual(card_file.pos(), orig_pos)

        # 4. Escape key cancels drag
        card_file.mousePressEvent(press_ev)
        card_file.mouseMoveEvent(move_ev)
        self.assertTrue(card_file._is_dragging_item)
        from PySide6.QtGui import QKeyEvent
        esc_ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key_Escape, Qt.NoModifier)
        card_file.keyPressEvent(esc_ev)
        self.assertFalse(card_file._is_dragging_item)
        self.assertEqual(card_file.pos(), orig_pos)

        gv.deleteLater()


if __name__ == "__main__":
    unittest.main()
