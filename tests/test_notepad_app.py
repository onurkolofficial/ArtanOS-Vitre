# -*- coding: utf-8 -*-
"""
Unit and integration tests for vitre-notepad (Not Defteri).
"""

import os
import sys
import unittest
import tempfile
from pathlib import Path

# Ensure application runs in offscreen/test mode
os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont, QColor
from PySide6.QtCore import Qt

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_notepad.editor import NotepadEditor
from src.vitre_notepad.toolbar import NotepadToolbar
from src.vitre_notepad.find_replace import FindReplaceBar
from src.vitre_notepad.status_bar import NotepadStatusBar
from src.vitre_notepad.markdown_preview import MarkdownPreviewWidget
from src.vitre_notepad.recent_manager import RecentManager
from src.vitre_notepad.window import (
    NotepadContentWidget, VitreNotepadWindow, create_notepad_widget
)
from src.vitre_files.operations import FileOperations
from src.vitre_shell.services.apps_manager import apps_manager


class TestNotepadEditor(unittest.TestCase):
    """Tests for NotepadEditor typography, search, and document tracking."""

    def setUp(self):
        self.editor = NotepadEditor(is_dark=True)

    def test_initial_state(self):
        self.assertEqual(self.editor.toPlainText(), "")
        self.assertEqual(self.editor._zoom_level, 0)

    def test_text_and_counts(self):
        self.editor.setPlainText("Hello World from Artan Linux Vitre Notepad")
        text = self.editor.toPlainText()
        self.assertEqual(len(text.split()), 7)
        self.assertEqual(len(text), 42)

    def test_typography_formatting(self):
        self.editor.setPlainText("Formatting Test Text")
        cursor = self.editor.textCursor()
        cursor.select(cursor.SelectionType.Document)
        self.editor.setTextCursor(cursor)

        # Bold
        self.editor.set_bold(True)
        fmt = self.editor.textCursor().charFormat()
        self.assertEqual(fmt.fontWeight(), QFont.Bold)

        # Italic
        self.editor.set_italic(True)
        fmt = self.editor.textCursor().charFormat()
        self.assertTrue(fmt.fontItalic())

        # Underline
        self.editor.set_underline(True)
        fmt = self.editor.textCursor().charFormat()
        self.assertTrue(fmt.fontUnderline())

        # Font size
        self.editor.set_font_size(24)
        fmt = self.editor.textCursor().charFormat()
        self.assertEqual(int(fmt.fontPointSize()), 24)

        # Font family
        self.editor.set_font_family("Inter")
        fmt = self.editor.textCursor().charFormat()
        self.assertIn("Inter", fmt.fontFamilies())

        # Clear formatting
        self.editor.clear_formatting()

    def test_zoom_handling(self):
        self.assertEqual(self.editor._zoom_level, 0)
        self.editor.zoom_in()
        self.assertEqual(self.editor._zoom_level, 1)
        self.editor.zoom_in()
        self.assertEqual(self.editor._zoom_level, 2)
        self.editor.zoom_out()
        self.assertEqual(self.editor._zoom_level, 1)
        self.editor.zoom_reset()
        self.assertEqual(self.editor._zoom_level, 0)

    def test_find_and_replace(self):
        sample = "The quick brown fox jumps over the lazy dog. The fox is fast."
        self.editor.setPlainText(sample)

        # Find count
        cur, total = self.editor.find_text("fox", match_case=False, whole_words=False)
        self.assertEqual(total, 2)

        # Case sensitive
        _, total_case = self.editor.find_text("The", match_case=True, whole_words=True)
        self.assertEqual(total_case, 2)

        _, total_lower = self.editor.find_text("the", match_case=True, whole_words=True)
        self.assertEqual(total_lower, 1)

        # Replace all
        count = self.editor.replace_all("fox", "cat", match_case=False, whole_words=False)
        self.assertEqual(count, 2)
        self.assertIn("quick brown cat", self.editor.toPlainText())
        self.assertNotIn("fox", self.editor.toPlainText())


class TestMarkdownPreview(unittest.TestCase):
    """Tests for MarkdownPreviewWidget rendering."""

    def test_render_markdown(self):
        preview = MarkdownPreviewWidget(is_dark=True)
        md_text = "# Title\n\nThis is **bold** text and `inline code`.\n\n- Item 1\n- Item 2"
        preview.render_markdown(md_text)
        rendered_plain = preview.browser.toPlainText()
        self.assertIn("Title", rendered_plain)
        self.assertIn("bold", rendered_plain)
        self.assertIn("inline code", rendered_plain)


class TestRecentManager(unittest.TestCase):
    """Tests for recent files manager."""

    def setUp(self):
        self.recent = RecentManager.instance()
        self.temp_file = tempfile.NamedTemporaryFile(suffix=".txt", delete=False)
        self.temp_file.write(b"Test recent content")
        self.temp_file.close()
        self.file_path = Path(self.temp_file.name)

    def tearDown(self):
        if self.file_path.exists():
            self.file_path.unlink()

    def test_add_and_get_recent(self):
        self.recent.add_file(self.file_path)
        recents = self.recent.get_recent_files()
        self.assertTrue(any(p.resolve() == self.file_path.resolve() for p in recents))


class TestNotepadContentWidget(unittest.TestCase):
    """Tests for NotepadContentWidget file lifecycle and markdown auto-toggle."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = Path(self.temp_dir.name)

        self.txt_file = self.dir_path / "notes.txt"
        self.txt_file.write_text("Standard note content.", encoding="utf-8")

        self.md_file = self.dir_path / "readme.md"
        self.md_file.write_text("# Readme\n\n- Feature 1\n- Feature 2", encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_open_blank(self):
        widget = NotepadContentWidget(initial_path=None)
        self.assertIsNone(widget._current_path)
        self.assertFalse(widget._is_modified)
        self.assertFalse(widget.preview.isVisible())

    def test_open_txt_file(self):
        widget = NotepadContentWidget(initial_path=self.txt_file)
        self.assertEqual(widget._current_path.resolve(), self.txt_file.resolve())
        self.assertEqual(widget.editor.toPlainText(), "Standard note content.")
        self.assertFalse(widget._is_modified)
        # TXT files do not auto-open markdown preview
        self.assertFalse(widget.preview.isVisible())

    def test_open_md_file_auto_preview(self):
        widget = NotepadContentWidget(initial_path=self.md_file)
        self.assertEqual(widget._current_path.resolve(), self.md_file.resolve())
        self.assertIn("# Readme", widget.editor.toPlainText())
        # MD files automatically activate markdown live preview
        self.assertFalse(widget.preview.isHidden())
        self.assertTrue(widget.toolbar.btn_markdown.isChecked())

    def test_save_and_modification(self):
        widget = NotepadContentWidget(initial_path=self.txt_file)
        self.assertFalse(widget._is_modified)
        cursor = widget.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        widget.editor.setTextCursor(cursor)
        widget.editor.insertPlainText(" Appended text.")
        self.assertTrue(widget._is_modified)
        success = widget.save_file()
        self.assertTrue(success)
        self.assertFalse(widget._is_modified)
        self.assertEqual(self.txt_file.read_text(encoding="utf-8"), "Standard note content. Appended text.")


    def test_tabbed_browsing(self):
        widget = NotepadContentWidget(initial_path=None)
        self.assertEqual(widget.tab_bar.count(), 1)

        # Open second tab with a file
        p2 = widget.new_tab(file_path=self.txt_file)
        self.assertEqual(widget.tab_bar.count(), 2)
        self.assertEqual(widget.current_page, p2)
        self.assertEqual(widget.editor.toPlainText(), "Standard note content.")

        # Open third tab with markdown file
        p3 = widget.new_tab(file_path=self.md_file)
        self.assertEqual(widget.tab_bar.count(), 3)
        self.assertEqual(widget.current_page, p3)
        self.assertFalse(widget.preview.isHidden())

        # Switch to previous tab
        widget.prev_tab()
        self.assertEqual(widget.current_page, p2)

        # Switch to next tab
        widget.next_tab()
        self.assertEqual(widget.current_page, p3)

        # Close tab
        closed = widget.close_tab(2)
        self.assertTrue(closed)
        self.assertEqual(widget.tab_bar.count(), 2)


class TestStandaloneWindow(unittest.TestCase):
    """Tests for VitreNotepadWindow standalone execution."""

    def test_window_creation(self):
        win = VitreNotepadWindow(initial_path=None)
        self.assertIsNotNone(win.content_widget)
        self.assertIsNotNone(win.titlebar)
        self.assertTrue(any(t in win.windowTitle() for t in ("Notepad", "Not Defteri")))
        # Tab bar should be attached to titlebar like Vitre Files
        self.assertEqual(win.titlebar.lay.indexOf(win.content_widget.tab_bar), 1)

    def test_factory_function(self):
        cw = create_notepad_widget()
        self.assertIsInstance(cw, NotepadContentWidget)


class TestQVitreColorDialog(unittest.TestCase):
    """Tests for acrylic QVitreColorDialog component."""

    def test_color_dialog_init(self):
        from src.vitre_shell.qvitre.dialog import QVitreColorDialog
        dlg = QVitreColorDialog(initial_color="#38bdf8")
        self.assertEqual(dlg.selected_color().name().upper(), "#38BDF8")
        self.assertEqual(len(dlg.swatch_buttons), 24)

    def test_color_dialog_rgb_channels(self):
        from src.vitre_shell.qvitre.dialog import QVitreColorDialog
        dlg = QVitreColorDialog(initial_color=QColor(10, 20, 30))
        self.assertEqual(dlg.slider_r.value(), 10)
        self.assertEqual(dlg.slider_g.value(), 20)
        self.assertEqual(dlg.slider_b.value(), 30)

        # Update sliders
        dlg.slider_r.setValue(100)
        dlg.slider_g.setValue(150)
        dlg.slider_b.setValue(200)
        self.assertEqual(dlg.selected_color(), QColor(100, 150, 200))
        self.assertEqual(dlg.hex_input.text().upper(), "#6496C8")

    def test_color_dialog_swatches(self):
        from src.vitre_shell.qvitre.dialog import QVitreColorDialog
        dlg = QVitreColorDialog(initial_color="#000000")
        dlg._set_color_from_hex("#EF4444")
        self.assertEqual(dlg.selected_color().name().upper(), "#EF4444")


class TestNotepadMenuBarAndFormatStrip(unittest.TestCase):
    """Tests for upper menu row (Dosya | Görünüm | Düzen) and lower format strip."""

    def setUp(self):
        self.widget = NotepadContentWidget(initial_path=None)

    def test_menu_buttons_present(self):
        tb = self.widget.toolbar
        self.assertIsNotNone(tb.btn_menu_file)
        self.assertIsNotNone(tb.btn_menu_view)
        self.assertIsNotNone(tb.btn_menu_edit)
        self.assertIsNotNone(tb.combo_font)
        self.assertIsNotNone(tb.combo_size)

    def test_image_format_buttons_present(self):
        tb = self.widget.toolbar
        format_buttons = [
            tb.btn_font, tb.btn_bold, tb.btn_italic, tb.btn_underline, tb.btn_strike,
            tb.btn_color, tb.btn_highlight, tb.btn_clear_fmt,
            tb.btn_align_left, tb.btn_align_center, tb.btn_align_right, tb.btn_align_justify,
            tb.btn_bullet, tb.btn_number, tb.btn_wrap, tb.btn_markdown
        ]
        for btn in format_buttons:
            self.assertIsNotNone(btn)
            self.assertTrue(hasattr(btn, "clicked") or hasattr(btn, "toggled"))

    def test_font_dialog_button_present(self):
        tb = self.widget.toolbar
        self.assertIsNotNone(tb.btn_font)
        self.assertTrue(hasattr(tb.btn_font, "clicked"))
        # Comboboxes in toolbar header should be hidden per user request
        self.assertFalse(tb.combo_font.isVisible())
        self.assertFalse(tb.combo_size.isVisible())

    def test_header_separator_present_and_styled(self):
        cw = self.widget
        self.assertTrue(hasattr(cw, "header_separator"))
        self.assertIsNotNone(cw.header_separator)
        self.assertEqual(cw.header_separator.height(), 1)
        self.assertIn("rgba(0, 0, 0", cw.header_separator.styleSheet())

        # Check theme switching
        cw.apply_theme(is_dark=False)
        self.assertIn("rgba(0, 0, 0, 0.15)", cw.header_separator.styleSheet())
        cw.apply_theme(is_dark=True)
        self.assertIn("rgba(0, 0, 0, 0.65)", cw.header_separator.styleSheet())

        # Check position in layout: header_separator must be directly before stack (text writing area)
        sep_idx = cw.root_layout.indexOf(cw.header_separator)
        stack_idx = cw.root_layout.indexOf(cw.stack)
        self.assertEqual(sep_idx, stack_idx - 1)


class TestQVitreFontDialog(unittest.TestCase):
    """Tests for acrylic frosted-glass QVitreFontDialog component."""

    def test_font_dialog_initialization(self):
        from src.vitre_shell.qvitre.dialog import QVitreFontDialog
        test_font = QFont("Inter", 16)
        test_font.setBold(True)
        test_font.setItalic(False)

        dlg = QVitreFontDialog(initial_font=test_font)
        self.assertEqual(dlg.selected_font().pointSize(), 16)
        self.assertTrue(dlg.selected_font().bold())
        self.assertFalse(dlg.selected_font().italic())
        self.assertGreater(dlg.family_list.count(), 0)
        self.assertGreater(dlg.size_list.count(), 0)

    def test_font_dialog_size_and_style_changes(self):
        from src.vitre_shell.qvitre.dialog import QVitreFontDialog
        dlg = QVitreFontDialog(initial_font=QFont("Inter", 12))
        dlg.size_spin.setValue(24)
        self.assertEqual(dlg.selected_font().pointSize(), 24)

        dlg.btn_bold.setChecked(True)
        dlg.btn_italic.setChecked(True)
        self.assertTrue(dlg.selected_font().bold())
        self.assertTrue(dlg.selected_font().italic())


class TestSystemAssociations(unittest.TestCase):
    """Tests file manager associations and app manager entries."""

    def test_ext_associations(self):
        self.assertEqual(FileOperations.get_file_association("txt"), "vitre-notepad")
        self.assertEqual(FileOperations.get_file_association("md"), "vitre-notepad")
        self.assertEqual(FileOperations.get_file_association("markdown"), "vitre-notepad")
        self.assertEqual(FileOperations.get_file_association("log"), "vitre-notepad")

    def test_apps_manager_catalog(self):
        apps = apps_manager.get_all_apps()
        notepad_app = next((a for a in apps if a.get("id") == "vitre-notepad"), None)
        self.assertIsNotNone(notepad_app)
        self.assertEqual(notepad_app.get("exec"), "vitre-notepad")


class TestWindowDraggingAndScrollContainment(unittest.TestCase):
    """Tests window dragging delegation, internal scroll detection, and boundary clamping."""

    def test_scroll_and_drag_properties(self):
        cw = NotepadContentWidget()
        self.assertTrue(getattr(cw, "has_internal_scroll", False))
        self.assertTrue(cw.property("has_internal_scroll"))
        self.assertTrue(cw.property("no_drag_scroll"))
        self.assertTrue(cw.tab_bar.property("no_drag_scroll"))
        self.assertTrue(cw.toolbar.property("no_drag_scroll"))
        self.assertTrue(cw.toolbar.format_row.property("no_drag_scroll"))
        self.assertGreaterEqual(cw.minimumWidth(), 520)

    def test_container_internal_scroll_configuration(self):
        from src.vitre_shell.window_manager.container import VitreWindowContainer
        container = VitreWindowContainer(app_id="vitre-notepad", title="Notepad")
        cw = NotepadContentWidget()
        container.set_content_widget(cw)

        self.assertTrue(container._has_internal_scroll)
        self.assertEqual(container.scroll_area.horizontalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.assertEqual(container.scroll_area.verticalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.assertEqual(container.scroll_area.horizontalScrollBar().value(), 0)

    def test_tabbar_window_handler_delegation(self):
        from src.vitre_shell.window_manager.container import VitreWindowContainer
        container = VitreWindowContainer(app_id="vitre-notepad", title="Notepad")
        cw = NotepadContentWidget()
        container.set_content_widget(cw)

        handler = cw.tab_bar._get_window_handler()
        self.assertEqual(handler, container.titlebar)


class TestNotepadMenuSeparatorsAndContextMenu(unittest.TestCase):
    """Tests for header separator visibility, menu button hover, and frosted context menu."""

    def setUp(self):
        self.cw = NotepadContentWidget()

    def test_header_separator_wa_translucent_disabled(self):
        """Header separator must not have WA_TranslucentBackground so that background color paints."""
        self.assertFalse(self.cw.header_separator.testAttribute(Qt.WA_TranslucentBackground))
        self.cw.header_separator.resize(100, 1)
        from PySide6.QtGui import QPixmap, QColor
        pix = QPixmap(100, 1)
        pix.fill(QColor(255, 255, 255))
        self.cw.header_separator.render(pix)
        rendered_col = pix.toImage().pixelColor(50, 0)
        # In dark mode, background is rgba(0, 0, 0, 0.65) over white, so it must not remain pure white
        self.assertNotEqual(rendered_col.name(), "#ffffff")

    def test_menu_row_and_button_hover_styles(self):
        """Menu row must be scoped and QPushButton#menuBtn:hover must be styled."""
        tb = self.cw.toolbar
        self.assertEqual(tb.menu_row.objectName(), "notepadMenuRow")
        self.assertIn("QWidget#notepadMenuRow", tb.menu_row.styleSheet())
        self.assertIn("QPushButton#menuBtn:hover", tb.styleSheet())
        self.assertIn("QPushButton#menuBtn:pressed", tb.styleSheet())

    def test_editor_vitre_context_menu(self):
        """NotepadEditor contextMenuEvent must create QVitreMenu with standard edit actions."""
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from PySide6.QtGui import QContextMenuEvent
        from PySide6.QtCore import QPoint

        editor = NotepadEditor(is_dark=True)
        self.assertTrue(editor.property("_has_custom_context_menu"))

        # Intercept exec
        exec_called = []
        orig_exec = QVitreMenu.exec
        def mock_exec(menu_self, pos=None):
            exec_called.append(menu_self)
            return None

        QVitreMenu.exec = mock_exec
        try:
            ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(10, 10), QPoint(10, 10))
            editor.contextMenuEvent(ev)
            self.assertEqual(len(exec_called), 1)
            menu = exec_called[0]
            self.assertIsInstance(menu, QVitreMenu)

            action_texts = [a.text() for a in menu.actions() if not a.isSeparator()]
            # All actions present
            self.assertTrue(any("Undo" in t or "Geri" in t for t in action_texts))
            self.assertTrue(any("Redo" in t or "Yinele" in t for t in action_texts))
            self.assertTrue(any("Cut" in t or "Kes" in t for t in action_texts))
            self.assertTrue(any("Copy" in t or "Kopyala" in t for t in action_texts))
            self.assertTrue(any("Paste" in t or "Yapıştır" in t for t in action_texts))
            self.assertTrue(any("Delete" in t or "Sil" in t for t in action_texts))
            self.assertTrue(any("Select All" in t or "Tümünü Seç" in t for t in action_texts))
        finally:
            QVitreMenu.exec = orig_exec


if __name__ == "__main__":
    unittest.main()

