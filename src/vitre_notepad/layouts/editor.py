# -*- coding: utf-8 -*-
"""
Vitre Notepad - Enhanced Rich Text & Markdown Editor
Subclasses QTextEdit with VitreTheme reactivity, custom VitreMenu context menus,
typography manipulation, zoom handling, and find/replace engine.
"""

from pathlib import Path
from typing import Optional, Tuple
from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtWidgets import QTextEdit, QApplication
from PySide6.QtGui import (
    QTextCursor, QTextCharFormat, QTextListFormat,
    QColor, QFont, QWheelEvent, QKeyEvent, QKeySequence,
    QTextDocument, QContextMenuEvent
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreMenu, VitreTheme, VitrePalette, Colors,
    apply_vitre_scrollbar_style
)
from src.vitre_notepad.core.constants import DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, DEFAULT_TAB_WIDTH


class NotepadEditor(QTextEdit):
    """
    Main text editing canvas with VitreTheme reactivity, typography controls,
    and VitreMenu context menu integration.
    """
    cursor_info_changed = Signal(int, int, int, int, int)  # line, col, words, chars, sel_chars
    format_state_changed = Signal(bool, bool, bool, bool, str, int)  # bold, italic, underline, strike, family, size
    zoom_changed = Signal(int)  # zoom percent
    file_dropped = Signal(Path)

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("notepadEditor")
        self.setAcceptDrops(True)
        self._zoom_level = 0
        self._base_font_size = DEFAULT_FONT_SIZE

        # Typography
        default_font = QFont(DEFAULT_FONT_FAMILY, self._base_font_size)
        default_font.setStyleHint(QFont.SansSerif)
        self.setFont(default_font)
        self.setTabStopDistance(DEFAULT_TAB_WIDTH * 8)

        # Signals
        self.cursorPositionChanged.connect(self._on_cursor_changed)
        self.textChanged.connect(self._on_text_changed)

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursorWidth(2)

        # Vitre Scrollbars
        apply_vitre_scrollbar_style(self.verticalScrollBar())
        apply_vitre_scrollbar_style(self.horizontalScrollBar())

        # Vitre Theme Reactivity
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self.is_dark = (palette.mode.value == "dark")
        text_color = palette.text_primary
        selection_bg = Colors.to_rgba(palette.accent, 0.35)
        selection_color = "#ffffff" if self.is_dark else "#0f172a"

        self.setStyleSheet(f"""
            QTextEdit#notepadEditor {{
                background-color: transparent;
                color: {text_color};
                selection-background-color: {selection_bg};
                selection-color: {selection_color};
                border: none;
                padding: 12px 16px;
            }}
        """)

    def apply_theme(self, is_dark: bool):
        """Backward-compatibility theme trigger."""
        self.is_dark = is_dark
        self.apply_palette(VitreTheme.current())

    def contextMenuEvent(self, event: QContextMenuEvent):
        """Presents the standardized VitreMenu context menu with dual icon slots."""
        cursor = self.textCursor()
        has_sel = cursor.hasSelection()
        doc = self.document()

        menu = VitreMenu(menu_width=250, parent=self)

        menu.add_action(_("Undo"), self.undo, left_icon="undo", shortcut="Ctrl+Z", enabled=doc.isUndoAvailable())
        menu.add_action(_("Redo"), self.redo, left_icon="redo", shortcut="Ctrl+Y", enabled=doc.isRedoAvailable())
        menu.add_separator()

        menu.add_action(_("Cut"), self.cut, left_icon="scissors", shortcut="Ctrl+X", enabled=has_sel)
        menu.add_action(_("Copy"), self.copy, left_icon="copy", shortcut="Ctrl+C", enabled=has_sel)
        menu.add_action(_("Paste"), self.paste, left_icon="paste", shortcut="Ctrl+V")
        menu.add_action(_("Delete"), self._delete_selection, left_icon="trash", shortcut="Del", enabled=has_sel)
        menu.add_separator()

        menu.add_action(_("Select All"), self.selectAll, left_icon="check", shortcut="Ctrl+A")

        # Format submenu
        fmt_menu = menu.add_submenu(_("Format"), left_icon="font")
        fmt_menu.add_action(_("Bold"), lambda: self.set_bold(not self.is_bold()), left_icon="bold", shortcut="Ctrl+B")
        fmt_menu.add_action(_("Italic"), lambda: self.set_italic(not self.is_italic()), left_icon="italic", shortcut="Ctrl+I")
        fmt_menu.add_action(_("Underline"), lambda: self.set_underline(not self.is_underline()), left_icon="underline", shortcut="Ctrl+U")

        menu.add_separator()
        menu.add_action(_("Go to Line..."), self.prompt_goto_line, left_icon="arrow-right", shortcut="Ctrl+G")
        menu.add_action(_("Insert Link..."), self.prompt_insert_link, left_icon="link", shortcut="Ctrl+K")

        menu.exec(event.globalPos())

    def _delete_selection(self):
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.removeSelectedText()

    # --- Typography Helpers ---

    def set_bold(self, enable: bool):
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Bold if enable else QFont.Weight.Normal)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    def is_bold(self) -> bool:
        return self.currentCharFormat().fontWeight() == QFont.Weight.Bold

    def set_italic(self, enable: bool):
        fmt = QTextCharFormat()
        fmt.setFontItalic(enable)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    def is_italic(self) -> bool:
        return self.currentCharFormat().fontItalic()

    def set_underline(self, enable: bool):
        fmt = QTextCharFormat()
        fmt.setFontUnderline(enable)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    def is_underline(self) -> bool:
        return self.currentCharFormat().fontUnderline()

    def set_strikethrough(self, enable: bool):
        fmt = QTextCharFormat()
        fmt.setFontStrikeOut(enable)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    def is_strikethrough(self) -> bool:
        return self.currentCharFormat().fontStrikeOut()

    def set_font_family(self, family: str):
        fmt = QTextCharFormat()
        fmt.setFontFamily(family)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    @property
    def font_size(self) -> int:
        return self._base_font_size

    def set_font_size(self, size: int):
        self._base_font_size = size
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size + self._zoom_level)
        self.mergeCurrentCharFormat(fmt)
        self._on_cursor_changed()

    def set_text_color(self, color: QColor):
        fmt = QTextCharFormat()
        fmt.setForeground(color)
        self.mergeCurrentCharFormat(fmt)

    def set_highlight_color(self, color: QColor):
        fmt = QTextCharFormat()
        fmt.setBackground(color)
        self.mergeCurrentCharFormat(fmt)

    def clear_formatting(self):
        cursor = self.textCursor()
        if cursor.hasSelection():
            clean_fmt = QTextCharFormat()
            clean_fmt.setFont(QFont(DEFAULT_FONT_FAMILY, self._base_font_size + self._zoom_level))
            cursor.setCharFormat(clean_fmt)
            self.setTextCursor(cursor)
        self._on_cursor_changed()

    # --- Alignment & Lists ---

    def set_text_alignment(self, alignment: Qt.AlignmentFlag):
        self.setAlignment(alignment)

    def toggle_bullet_list(self):
        cursor = self.textCursor()
        current_list = cursor.currentList()
        if current_list:
            cursor.createList(QTextListFormat.ListStyle.ListDisc)
        else:
            list_fmt = QTextListFormat()
            list_fmt.setStyle(QTextListFormat.ListStyle.ListDisc)
            cursor.createList(list_fmt)

    insert_bullet_list = toggle_bullet_list

    def toggle_number_list(self):
        cursor = self.textCursor()
        list_fmt = QTextListFormat()
        list_fmt.setStyle(QTextListFormat.ListStyle.ListDecimal)
        cursor.createList(list_fmt)

    insert_numbered_list = toggle_number_list

    @property
    def word_wrap(self) -> bool:
        return self.lineWrapMode() == QTextEdit.LineWrapMode.WidgetWidth

    def toggle_word_wrap(self, enable: bool):
        if enable:
            self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        else:
            self.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)

    # --- Zoom Engine ---

    @property
    def zoom_level(self) -> int:
        return self.zoom_percentage()

    def zoom_in(self):
        if self._zoom_level < 10:
            self._zoom_level += 1
            self.zoomIn(1)
            self.zoom_changed.emit(self.zoom_percentage())

    def zoom_out(self):
        if self._zoom_level > -5:
            self._zoom_level -= 1
            self.zoomOut(1)
            self.zoom_changed.emit(self.zoom_percentage())

    def zoom_reset(self):
        if self._zoom_level != 0:
            if self._zoom_level > 0:
                self.zoomOut(self._zoom_level)
            else:
                self.zoomIn(-self._zoom_level)
            self._zoom_level = 0
            self.zoom_changed.emit(100)

    def zoom_percentage(self) -> int:
        return int(100 + (self._zoom_level * 10))

    def wheelEvent(self, event: QWheelEvent):
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_in()
            elif delta < 0:
                self.zoom_out()
            event.accept()
        else:
            super().wheelEvent(event)

    # --- Search & Replace Engine ---

    def find_text(self, query: str, match_case: bool = False, whole_words: bool = False, backward: bool = False):
        total = self.count_matches(query, match_case, whole_words)
        if total == 0 or not query:
            return (0, 0)

        flags = QTextDocument.FindFlag(0)
        if match_case:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindFlag.FindWholeWords
        if backward:
            flags |= QTextDocument.FindFlag.FindBackward

        found = self.find(query, flags)
        if not found:
            # Wrap around search
            cursor = self.textCursor()
            if backward:
                cursor.movePosition(QTextCursor.MoveOperation.End)
            else:
                cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.setTextCursor(cursor)
            found = self.find(query, flags)

        if not found:
            return (0, total)

        # Calculate 1-based index of current cursor
        current_pos = self.textCursor().position()
        doc = self.document()
        test_cursor = QTextCursor(doc)
        idx = 0
        c_flags = QTextDocument.FindFlag(0)
        if match_case:
            c_flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            c_flags |= QTextDocument.FindFlag.FindWholeWords
        while True:
            test_cursor = doc.find(query, test_cursor, c_flags)
            if test_cursor.isNull():
                break
            idx += 1
            if test_cursor.position() >= current_pos:
                break

        return (max(1, idx), total)

    def count_matches(self, query: str, match_case: bool = False, whole_words: bool = False) -> int:
        if not query:
            return 0
        doc = self.document()
        flags = QTextDocument.FindFlag(0)
        if match_case:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindFlag.FindWholeWords

        cursor = QTextCursor(doc)
        count = 0
        while True:
            cursor = doc.find(query, cursor, flags)
            if cursor.isNull():
                break
            count += 1
        return count

    def replace_text(self, query: str, replacement: str, match_case: bool = False, whole_words: bool = False):
        cursor = self.textCursor()
        has_match = False
        if cursor.hasSelection():
            sel_text = cursor.selectedText()
            matches = (sel_text == query) if match_case else (sel_text.lower() == query.lower())
            if matches:
                cursor.insertText(replacement)
                self.setTextCursor(cursor)
                has_match = True

        if not has_match:
            found = self.find_text(query, match_case, whole_words, backward=False)
            if found != (0, 0) and self.textCursor().hasSelection():
                cursor = self.textCursor()
                cursor.insertText(replacement)
                self.setTextCursor(cursor)

        return self.find_text(query, match_case, whole_words, backward=False)

    replace_selected = replace_text

    def replace_all(self, query: str, replacement: str, match_case: bool = False, whole_words: bool = False) -> int:
        if not query:
            return 0
        doc = self.document()
        flags = QTextDocument.FindFlag(0)
        if match_case:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindFlag.FindWholeWords

        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        count = 0
        while True:
            cursor = doc.find(query, cursor, flags)
            if cursor.isNull():
                break
            cursor.insertText(replacement)
            count += 1
        cursor.endEditBlock()
        return count

    # --- Signals & Cursor Tracking ---

    def _on_cursor_changed(self):
        cursor = self.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.positionInBlock() + 1

        text = self.toPlainText()
        words = len(text.split()) if text else 0
        chars = len(text)
        sel_chars = len(cursor.selectedText()) if cursor.hasSelection() else 0

        self.cursor_info_changed.emit(line, col, words, chars, sel_chars)

        fmt = self.currentCharFormat()
        is_b = fmt.fontWeight() >= QFont.Weight.Bold
        is_i = fmt.fontItalic()
        is_u = fmt.fontUnderline()
        is_s = fmt.fontStrikeOut()
        fams = fmt.fontFamilies()
        family = fams[0] if (isinstance(fams, (list, tuple)) and fams) else DEFAULT_FONT_FAMILY
        size = int(fmt.fontPointSize()) or self._base_font_size
        self.format_state_changed.emit(is_b, is_i, is_u, is_s, family, size)

    def _on_text_changed(self):
        self._on_cursor_changed()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                path = Path(urls[0].toLocalFile())
                self.file_dropped.emit(path)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def prompt_goto_line(self):
        """Prompts user to jump to a specific line number using VitreInputDialog."""
        from src.vitre_ui import VitreInputDialog
        doc = self.document()
        total_lines = max(1, doc.blockCount())
        curr_line = self.textCursor().blockNumber() + 1

        target_line, ok = VitreInputDialog.getInt(
            parent=self.window() or self,
            title=_("Go to Line"),
            label=_("Enter line number (1 - {total}):", total=total_lines),
            value=curr_line,
            min_val=1,
            max_val=total_lines,
        )
        if ok and 1 <= target_line <= total_lines:
            self.goto_line(target_line)

    def goto_line(self, line_num: int):
        """Moves text cursor to the beginning of the specified line (1-indexed)."""
        doc = self.document()
        block = doc.findBlockByLineNumber(line_num - 1)
        if block.isValid():
            cursor = QTextCursor(block)
            self.setTextCursor(cursor)
            self.ensureCursorVisible()

    def prompt_insert_link(self):
        """Prompts user to insert a Markdown/URL link using VitreInputDialog."""
        from src.vitre_ui import VitreInputDialog
        cursor = self.textCursor()
        sel_text = cursor.selectedText() or _("link text")

        url, ok = VitreInputDialog.getText(
            parent=self.window() or self,
            title=_("Insert Link"),
            label=_("Enter target URL:"),
            text="https://",
        )
        if ok and url.strip():
            cursor.insertText(f"[{sel_text}]({url.strip()})")
