# -*- coding: utf-8 -*-
"""
Tests for Vitre Notepad Modular Architecture:
- Core constants and text utilities
- Data models (DocumentItem)
- Data storage (RecentStorage, EditorSettings)
- Controller (NotepadController)
"""

import unittest
import tempfile
import shutil
from pathlib import Path

from PySide6.QtWidgets import QApplication

from src.vitre_notepad.core.constants import (
    APP_ID, APP_TITLE, APP_VERSION,
    MARKDOWN_EXTENSIONS, CODE_EXTENSIONS, TEXT_EXTENSIONS,
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_notepad.core.text_utils import (
    count_words, count_lines, count_chars, estimate_reading_time_minutes,
    is_markdown_file, detect_file_encoding, format_cursor_pos, format_counts_summary
)
from src.vitre_notepad.data.models.document_item import DocumentItem
from src.vitre_notepad.data.storage.recent_storage import RecentStorage
from src.vitre_notepad.data.storage.editor_settings import EditorSettings
from src.vitre_notepad.controllers.notepad_controller import NotepadController


class TestNotepadCore(unittest.TestCase):
    """Verifies core constants and text utilities."""

    def test_constants(self):
        self.assertEqual(APP_ID, "vitre-notepad")
        self.assertIn(APP_TITLE, ["Notepad", "Not Defteri"])
        self.assertIn(".md", MARKDOWN_EXTENSIONS)
        self.assertIn(".txt", TEXT_EXTENSIONS)
        self.assertIn(".py", CODE_EXTENSIONS)
        self.assertGreater(DEFAULT_WIDTH, MIN_WIDTH)
        self.assertGreater(DEFAULT_HEIGHT, MIN_HEIGHT)

    def test_text_utils(self):
        sample = "Hello world! This is a test.\nSecond line with some words."
        self.assertEqual(count_words(sample), 11)
        self.assertEqual(count_lines(sample), 2)
        self.assertEqual(count_chars(sample), len(sample))
        self.assertEqual(count_chars(sample, without_spaces=True), len(sample) - 10)
        self.assertEqual(estimate_reading_time_minutes(sample), 1)

        self.assertTrue(is_markdown_file(Path("notes.md")))
        self.assertTrue(is_markdown_file("README.markdown"))
        self.assertFalse(is_markdown_file("todo.txt"))

        self.assertEqual(format_cursor_pos(5, 12), "Ln 5, Col 12")
        self.assertIn("10", format_counts_summary(10, 50, 0))
        self.assertIn("5 sel", format_counts_summary(10, 50, 5))


class TestNotepadData(unittest.TestCase):
    """Verifies DocumentItem, RecentStorage, and EditorSettings."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_document_item(self):
        item = DocumentItem()
        self.assertTrue(item.is_untitled)
        self.assertIn("Untitled", item.title)
        self.assertFalse(item.is_modified)

        test_file = self.temp_dir / "guide.md"
        test_file.write_text("# Title\n\nContent", encoding="utf-8")

        item2 = DocumentItem(path=test_file)
        self.assertEqual(item2.title, "guide.md")
        self.assertTrue(item2.is_markdown)
        self.assertFalse(item2.is_untitled)

        item2.touch()
        self.assertTrue(item2.is_modified)

        item2.mark_saved(test_file)
        self.assertFalse(item2.is_modified)

    def test_recent_storage(self):
        storage = RecentStorage(config_dir=self.temp_dir)
        self.assertEqual(len(storage.get_recent_files()), 0)

        f1 = self.temp_dir / "test1.txt"
        f1.write_text("1", encoding="utf-8")
        f2 = self.temp_dir / "test2.md"
        f2.write_text("2", encoding="utf-8")

        storage.add_file(f1)
        storage.add_file(f2)
        recent = storage.get_recent_files()
        self.assertEqual(len(recent), 2)
        self.assertEqual(recent[0], f2.resolve())

        # Test persistence
        storage2 = RecentStorage(config_dir=self.temp_dir)
        self.assertEqual(len(storage2.get_recent_files()), 2)

        storage2.remove_file(f1)
        self.assertEqual(len(storage2.get_recent_files()), 1)
        storage2.clear()
        self.assertEqual(len(storage2.get_recent_files()), 0)

    def test_editor_settings(self):
        settings = EditorSettings(config_dir=self.temp_dir)
        self.assertTrue(settings.word_wrap)
        self.assertEqual(settings.tab_size, 4)

        settings.set("tab_size", 2)
        settings.set("word_wrap", False)

        settings2 = EditorSettings(config_dir=self.temp_dir)
        self.assertEqual(settings2.tab_size, 2)
        self.assertFalse(settings2.word_wrap)


class TestNotepadController(unittest.TestCase):
    """Verifies NotepadController tab and document operations."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.controller = NotepadController()

    def tearDown(self):
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def test_document_lifecycle(self):
        # 1. New Document
        doc1 = self.controller.new_document()
        self.assertIsNotNone(doc1)
        self.assertEqual(self.controller.tab_count, 1)
        self.assertEqual(self.controller.current_document, doc1)

        # 2. Add Second Document
        test_file = self.temp_dir / "sample.txt"
        test_file.write_text("Hello controller", encoding="utf-8")
        doc2 = self.controller.open_file(test_file)
        self.assertEqual(self.controller.tab_count, 2)
        self.assertEqual(self.controller.current_index, 1)
        self.assertEqual(self.controller.current_document, doc2)

        # 3. Next and Prev Tab
        self.controller.prev_document()
        self.assertEqual(self.controller.current_index, 0)
        self.assertEqual(self.controller.current_document, doc1)

        self.controller.next_document()
        self.assertEqual(self.controller.current_index, 1)
        self.assertEqual(self.controller.current_document, doc2)

        # 4. Close Tab
        self.controller.close_document(1)
        self.assertEqual(self.controller.tab_count, 1)
        self.assertEqual(self.controller.current_document, doc1)

        # 5. Close Last Tab -> automatically creates new document
        self.controller.close_document(0)
        self.assertEqual(self.controller.tab_count, 1)
        self.assertIsNotNone(self.controller.current_document)


if __name__ == "__main__":
    unittest.main()
