# -*- coding: utf-8 -*-
"""
Tests for Vitre Split / Column & Row Resize Themed Cursors.
Verifies:
1. Vector rendering of SplitHCursor (<|>) and SplitVCursor for all themes.
2. String alias resolution (col-resize, col_resize, row-resize, row_resize, split_h, split_v).
3. Resize cursor detection in cursor_service.is_resize_cursor.
4. HeaderView cursor interception by VitreCursorFilter.
5. XCursor compiled assets existence.
"""

import os
import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QHeaderView
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.services.cursor_service import cursor_service, CursorThemeType, VitreCursorFilter
from src.vitre_files.layouts.file_views import FilesListView


class TestSplitCursors(unittest.TestCase):
    def setUp(self):
        self._orig_theme = cursor_service.theme

    def tearDown(self):
        cursor_service.set_theme(self._orig_theme)

    def test_split_cursors_render_all_themes(self):
        """SplitH and SplitV must produce valid non-null vector pixmaps across all themes."""
        for theme in CursorThemeType.ALL:
            cursor_service.set_theme(theme)
            cur_h = cursor_service.cursor(Qt.CursorShape.SplitHCursor)
            cur_v = cursor_service.cursor(Qt.CursorShape.SplitVCursor)

            self.assertFalse(cur_h.pixmap().isNull(), f"SplitH pixmap is null for theme {theme}")
            self.assertFalse(cur_v.pixmap().isNull(), f"SplitV pixmap is null for theme {theme}")
            self.assertGreater(cur_h.pixmap().width(), 0)
            self.assertGreater(cur_v.pixmap().width(), 0)

            # Hotspots must be centered
            self.assertEqual(cur_h.hotSpot().x(), cur_h.pixmap().width() // 2)
            self.assertEqual(cur_h.hotSpot().y(), cur_h.pixmap().height() // 2)
            self.assertEqual(cur_v.hotSpot().x(), cur_v.pixmap().width() // 2)
            self.assertEqual(cur_v.hotSpot().y(), cur_v.pixmap().height() // 2)

    def test_string_alias_resolutions(self):
        """String aliases (col-resize, col_resize, row-resize, row_resize, split_h, split_v) must resolve."""
        split_h = cursor_service.cursor("split_h")
        col_resize_dash = cursor_service.cursor("col-resize")
        col_resize_under = cursor_service.cursor("col_resize")

        self.assertEqual(split_h.pixmap().cacheKey(), col_resize_dash.pixmap().cacheKey())
        self.assertEqual(split_h.pixmap().cacheKey(), col_resize_under.pixmap().cacheKey())

        split_v = cursor_service.cursor("split_v")
        row_resize_dash = cursor_service.cursor("row-resize")
        row_resize_under = cursor_service.cursor("row_resize")

        self.assertEqual(split_v.pixmap().cacheKey(), row_resize_dash.pixmap().cacheKey())
        self.assertEqual(split_v.pixmap().cacheKey(), row_resize_under.pixmap().cacheKey())

    def test_is_resize_cursor_detection(self):
        """cursor_service.is_resize_cursor must recognize both QCursor shapes and rendered pixmaps."""
        cur_h = cursor_service.cursor(Qt.CursorShape.SplitHCursor)
        cur_v = cursor_service.cursor(Qt.CursorShape.SplitVCursor)

        self.assertTrue(cursor_service.is_resize_cursor(cur_h))
        self.assertTrue(cursor_service.is_resize_cursor(cur_v))

    def test_header_view_cursor_filter_interception(self):
        """When SplitHCursor is set on a header view, VitreCursorFilter must assign the themed vector cursor."""
        filt = VitreCursorFilter(cursor_service)
        app.installEventFilter(filt)

        lv = FilesListView()
        hdr = lv.horizontalHeader()
        lv.show()
        app.processEvents()

        # Simulate Qt setting SplitHCursor on the header
        hdr.setCursor(Qt.CursorShape.SplitHCursor)
        app.processEvents()

        expected = cursor_service.cursor("split_h")
        self.assertFalse(hdr.cursor().pixmap().isNull())
        self.assertEqual(hdr.cursor().pixmap().cacheKey(), expected.pixmap().cacheKey())

        # Simulate header resetting to arrow
        hdr.setCursor(Qt.CursorShape.ArrowCursor)
        app.processEvents()

        expected_arrow = cursor_service.cursor("arrow")
        self.assertEqual(hdr.cursor().pixmap().cacheKey(), expected_arrow.pixmap().cacheKey())

        lv.deleteLater()

    def test_xcursor_theme_files_exist(self):
        """Generated XCursor theme directories must contain split_h, split_v, col-resize, and row-resize."""
        cursors_dir = Path(__file__).resolve().parent.parent / "config" / "cursors"
        for theme_name in ["vitre_dark_24", "vitre_light_24", "vitre_white_glass_24", "vitre_black_glass_24"]:
            td = cursors_dir / theme_name / "cursors"
            self.assertTrue(td.exists(), f"Theme dir {td} does not exist")
            for shape in ["split_h", "split_v", "col-resize", "row-resize"]:
                f = td / shape
                self.assertTrue(f.exists(), f"File {shape} does not exist in {td}")
                self.assertGreater(f.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()

