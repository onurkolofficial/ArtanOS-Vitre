# -*- coding: utf-8 -*-
"""
Lifecycle and UI integration tests for Vitre Notepad:
- DocumentPage, Editor, Status Bar, Tab Bar
- NotepadMainView / NotepadContentWidget
- VitreNotepadWindow and shortcuts
- VitreNotepadApp
"""

import unittest
import tempfile
import shutil
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.vitre_notepad.window import VitreNotepadWindow, NotepadContentWidget
from src.vitre_notepad.views.main_view import NotepadMainView
from src.vitre_notepad.layouts.editor import NotepadEditor
from src.vitre_notepad.layouts.status_bar import NotepadStatusBar
from src.vitre_notepad.layouts.tab_bar import NotepadTabBar
from src.vitre_notepad.layouts.document_page import DocumentPage
from src.vitre_notepad.app import VitreNotepadApp


class TestNotepadWidgets(unittest.TestCase):
    """Verifies individual notepad UI components."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_editor_functionality(self):
        editor = NotepadEditor(is_dark=True)
        editor.setPlainText("First line of text\nSecond line with keyword")

        # Test search
        cur, tot = editor.find_text("line", match_case=False, whole_words=False)
        self.assertEqual(tot, 2)
        self.assertEqual(cur, 1)

        # Test replace
        cur2, tot2 = editor.replace_text("keyword", "replacement", match_case=False, whole_words=False)
        self.assertIn("replacement", editor.toPlainText())

        # Test zoom
        editor.zoom_in()
        self.assertGreater(editor.zoom_level, 100)
        editor.zoom_reset()
        self.assertEqual(editor.zoom_level, 100)

    def test_tab_bar(self):
        tab_bar = NotepadTabBar(is_dark=True)
        idx0 = tab_bar.add_tab("tab-1", "notes.txt", is_markdown=False)
        idx1 = tab_bar.add_tab("tab-2", "readme.md", is_markdown=True)

        self.assertEqual(tab_bar.count(), 2)
        self.assertEqual(tab_bar.current_index(), 1)

        tab_bar.set_current_index(0)
        self.assertEqual(tab_bar.current_index(), 0)

        tab_bar.set_tab_title(0, "notes_updated.txt")
        self.assertEqual(tab_bar.get_tab_title(0), "notes_updated.txt")

        tab_bar.remove_tab(1)
        self.assertEqual(tab_bar.count(), 1)

    def test_document_page(self):
        test_file = self.temp_dir / "sample.md"
        test_file.write_text("# Hello Markdown", encoding="utf-8")

        page = DocumentPage(file_path=test_file, is_dark=True)
        self.assertEqual(page.get_display_title(), "sample.md")
        self.assertTrue(page.is_markdown)
        self.assertEqual(page.get_file_format_label(), "Markdown (*.md)")
        self.assertIn("Hello Markdown", page.editor.toPlainText())

        # Toggle markdown preview
        is_preview = page.toggle_markdown_preview(True)
        self.assertTrue(is_preview)
        self.assertFalse(page.preview.isHidden())


class TestNotepadMainViewAndWindow(unittest.TestCase):
    """Verifies NotepadMainView, NotepadContentWidget, and VitreNotepadWindow."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_main_view_operations(self):
        view = NotepadContentWidget()
        self.assertIsNotNone(view.current_page)
        self.assertEqual(view.tab_bar.count(), 1)

        # Create second tab
        p2 = view.new_tab()
        self.assertEqual(view.tab_bar.count(), 2)
        self.assertEqual(view.current_page, p2)

        # Type in editor
        view.current_page.editor.setPlainText("Hello World from test")
        self.assertTrue(view.current_page.is_modified)

        # Tab navigation
        view.prev_tab()
        self.assertEqual(view.tab_bar.current_index(), 0)
        view.next_tab()
        self.assertEqual(view.tab_bar.current_index(), 1)

        # Close modified tab with save cancelled or forced discard
        view.current_page._is_modified = False  # Mark clean to close without modal prompt
        closed = view.close_tab(1)
        self.assertTrue(closed)
        self.assertEqual(view.tab_bar.count(), 1)

    def test_confirm_save_page_vitre_dialog(self):
        """Verifies _confirm_save_page responds correctly to VitreMessageBox outcomes."""
        from unittest.mock import patch
        from src.vitre_ui.dialogs.message_box import VitreMessageBox

        view = NotepadContentWidget()
        page = view.current_page
        page.editor.setPlainText("Unsaved content")
        self.assertTrue(page.is_modified)

        # 1. When user clicks Cancel -> should return False and keep page unsaved
        with patch.object(VitreMessageBox, "save_discard_cancel", return_value=VitreMessageBox.Cancel):
            self.assertFalse(view._confirm_save_page(page))

        # 2. When user clicks Discard -> should return True (allowing close without saving)
        with patch.object(VitreMessageBox, "save_discard_cancel", return_value=VitreMessageBox.Discard):
            self.assertTrue(view._confirm_save_page(page))

        # 3. Clean up
        page._is_modified = False
        view.close()

    def test_window_instantiation(self):
        test_file = self.temp_dir / "doc.txt"
        test_file.write_text("Sample window content", encoding="utf-8")

        window = VitreNotepadWindow(initial_path=test_file)
        self.assertEqual(window.app_id, "vitre-notepad")
        self.assertIsNotNone(window.content_widget)
        self.assertEqual(window.content_widget.tab_bar.count(), 1)
        self.assertIn("doc.txt", window.content_widget.current_page.get_display_title())

        # Verify header bar: App title text is hidden (tabbed UI), icon is shown, OS title updated
        self.assertFalse(window.is_title_visible())
        self.assertTrue(window.header_bar.title_lbl.isHidden())
        self.assertFalse(window.header_bar.icon_lbl.isHidden())
        self.assertTrue(window.header_bar.subtitle_lbl.isHidden())
        self.assertIn("doc.txt", window.windowTitle())

        # Clean up window
        window.content_widget.current_page._is_modified = False
        window.close()

    def test_app_lifecycle(self):
        app = VitreNotepadApp()
        self.assertEqual(app.app_id, "vitre-notepad")
        self.assertFalse(app.single_instance_enabled)


if __name__ == "__main__":
    unittest.main()
