# -*- coding: utf-8 -*-
"""
Vitre Notepad - Core Rich Text & Markdown Editor
Subclasses QTextEdit with rich styling, typography manipulation,
zoom handling, find/replace engine, and drag & drop support.
"""

from pathlib import Path
from typing import Optional, Tuple
from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtWidgets import QTextEdit, QApplication
from PySide6.QtGui import (
    QTextCursor, QTextCharFormat, QTextListFormat,
    QColor, QFont, QWheelEvent, QKeyEvent, QKeySequence,
    QTextDocument
)

from src.vitre_shell.core.i18n import _


class NotepadEditor(QTextEdit):
    """
    Main text editing canvas with typography controls and search capabilities.
    """
    cursor_info_changed = Signal(int, int, int, int, int)  # line, col, words, chars, sel_chars
    format_state_changed = Signal(bool, bool, bool, bool, str, int) # bold, italic, underline, strike, family, size
    zoom_changed = Signal(int) # zoom percent
    file_dropped = Signal(Path)

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("notepadEditor")
        self.setAcceptDrops(True)
        self.setProperty("_has_custom_context_menu", True)
        self.setProperty("_vitre_custom_menu_active", True)
        self._zoom_level = 0
        self._base_font_size = 12

        # Default typography
        default_font = QFont("Inter", self._base_font_size)
        default_font.setStyleHint(QFont.SansSerif)
        self.setFont(default_font)

        # Tab stop width (4 spaces equivalent)
        self.setTabStopDistance(32)

        # Connect internal signals
        self.cursorPositionChanged.connect(self._on_cursor_changed)
        self.textChanged.connect(self._on_text_changed)

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursorWidth(2)

        self.apply_theme(is_dark)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            bg = "rgba(10, 15, 26, 0.35)"
            text_color = "#f8fafc"
            selection_bg = "rgba(56, 189, 248, 0.40)"
            selection_color = "#ffffff"
            sb_track = "transparent"
            sb_handle = "rgba(255, 255, 255, 0.18)"
            sb_handle_hover = "rgba(56, 189, 248, 0.65)"
            sb_handle_pressed = "#38bdf8"
        else:
            bg = "rgba(255, 255, 255, 0.40)"
            text_color = "#0f172a"
            selection_bg = "rgba(2, 132, 199, 0.30)"
            selection_color = "#0f172a"
            sb_track = "transparent"
            sb_handle = "rgba(0, 0, 0, 0.18)"
            sb_handle_hover = "rgba(2, 132, 199, 0.65)"
            sb_handle_pressed = "#0284c7"

        self.setStyleSheet(f"""
            QTextEdit#notepadEditor {{
                background-color: {bg};
                color: {text_color};
                border: none;
                padding: 16px 20px;
                selection-background-color: {selection_bg};
                selection-color: {selection_color};
                line-height: 1.5;
            }}
            QScrollBar:vertical {{
                background: {sb_track};
                width: 8px;
                margin: 4px 2px 4px 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {sb_handle};
                border-radius: 4px;
                min-height: 28px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {sb_handle_hover};
            }}
            QScrollBar::handle:vertical:pressed {{
                background: {sb_handle_pressed};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            QScrollBar:horizontal {{
                background: {sb_track};
                height: 8px;
                margin: 0px 4px 2px 4px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {sb_handle};
                border-radius: 4px;
                min-width: 28px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {sb_handle_hover};
            }}
            QScrollBar::handle:horizontal:pressed {{
                background: {sb_handle_pressed};
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """)

    # -------------------------------------------------------------------------
    # Typography & Formatting
    # -------------------------------------------------------------------------
    def set_bold(self, bold: bool):
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Bold if bold else QFont.Normal)
        self._apply_char_format(fmt)

    def set_italic(self, italic: bool):
        fmt = QTextCharFormat()
        fmt.setFontItalic(italic)
        self._apply_char_format(fmt)

    def set_underline(self, underline: bool):
        fmt = QTextCharFormat()
        fmt.setFontUnderline(underline)
        self._apply_char_format(fmt)

    def set_strikethrough(self, strike: bool):
        fmt = QTextCharFormat()
        fmt.setFontStrikeOut(strike)
        self._apply_char_format(fmt)

    def set_font_family(self, family: str):
        fmt = QTextCharFormat()
        fmt.setFontFamilies([family])
        self._apply_char_format(fmt)
        cursor = self.textCursor()
        if not cursor.hasSelection():
            f = self.font()
            f.setFamily(family)
            self.setFont(f)

    def set_font_size(self, size: int):
        self._base_font_size = size
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        self._apply_char_format(fmt)
        cursor = self.textCursor()
        if not cursor.hasSelection():
            f = self.font()
            f.setPointSize(size)
            self.setFont(f)

    def set_text_color(self, color: QColor):
        fmt = QTextCharFormat()
        fmt.setForeground(color)
        self._apply_char_format(fmt)

    def set_highlight_color(self, color: QColor):
        fmt = QTextCharFormat()
        fmt.setBackground(color)
        self._apply_char_format(fmt)

    def clear_formatting(self):
        cursor = self.textCursor()
        if cursor.hasSelection():
            clean_fmt = QTextCharFormat()
            clean_fmt.setFontPointSize(self._base_font_size)
            clean_fmt.setFontWeight(QFont.Normal)
            clean_fmt.setFontItalic(False)
            clean_fmt.setFontUnderline(False)
            clean_fmt.setFontStrikeOut(False)
            clean_fmt.setForeground(QColor("#f8fafc" if self.is_dark else "#0f172a"))
            clean_fmt.setBackground(Qt.transparent)
            cursor.setCharFormat(clean_fmt)
        else:
            self.setCurrentCharFormat(QTextCharFormat())

    def _apply_char_format(self, fmt: QTextCharFormat):
        cursor = self.textCursor()
        if cursor.hasSelection():
            cursor.mergeCharFormat(fmt)
        else:
            self.mergeCurrentCharFormat(fmt)
        self.setFocus()

    def set_text_alignment(self, align: Qt.AlignmentFlag):
        self.setAlignment(align)
        self.setFocus()

    def insert_bullet_list(self):
        cursor = self.textCursor()
        cursor.beginEditBlock()
        list_fmt = QTextListFormat()
        list_fmt.setStyle(QTextListFormat.ListDisc)
        cursor.createList(list_fmt)
        cursor.endEditBlock()
        self.setFocus()

    def insert_numbered_list(self):
        cursor = self.textCursor()
        cursor.beginEditBlock()
        list_fmt = QTextListFormat()
        list_fmt.setStyle(QTextListFormat.ListDecimal)
        cursor.createList(list_fmt)
        cursor.endEditBlock()
        self.setFocus()

    def toggle_word_wrap(self, wrap: bool):
        if wrap:
            self.setLineWrapMode(QTextEdit.WidgetWidth)
        else:
            self.setLineWrapMode(QTextEdit.NoWrap)

    # -------------------------------------------------------------------------
    # Zoom Handling
    # -------------------------------------------------------------------------
    def zoom_in(self):
        self._zoom_level = min(self._zoom_level + 1, 20)
        self.zoomIn(1)
        self._emit_zoom()

    def zoom_out(self):
        self._zoom_level = max(self._zoom_level - 1, -10)
        self.zoomOut(1)
        self._emit_zoom()

    def zoom_reset(self):
        if self._zoom_level > 0:
            self.zoomOut(self._zoom_level)
        elif self._zoom_level < 0:
            self.zoomIn(abs(self._zoom_level))
        self._zoom_level = 0
        self._emit_zoom()

    def _emit_zoom(self):
        percent = int(100 * (1.1 ** self._zoom_level))
        self.zoom_changed.emit(percent)

    def wheelEvent(self, e: QWheelEvent):
        if e.modifiers() & Qt.ControlModifier:
            delta = e.angleDelta().y()
            if delta > 0:
                self.zoom_in()
            elif delta < 0:
                self.zoom_out()
            e.accept()
        else:
            super().wheelEvent(e)

    # -------------------------------------------------------------------------
    # Status & Cursor Tracking
    # -------------------------------------------------------------------------
    def _on_cursor_changed(self):
        cursor = self.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.columnNumber() + 1
        sel_chars = len(cursor.selectedText()) if cursor.hasSelection() else 0

        text = self.toPlainText()
        words = len(text.split()) if text else 0
        chars = len(text)

        self.cursor_info_changed.emit(line, col, words, chars, sel_chars)

        # Inspect format at cursor
        fmt = cursor.charFormat()
        bold = fmt.fontWeight() == QFont.Bold
        italic = fmt.fontItalic()
        underline = fmt.fontUnderline()
        strike = fmt.fontStrikeOut()
        family = fmt.fontFamilies()[0] if fmt.fontFamilies() else self.font().family()
        size = int(fmt.fontPointSize()) if fmt.fontPointSize() > 0 else self._base_font_size

        self.format_state_changed.emit(bold, italic, underline, strike, family, size)

    def _on_text_changed(self):
        self._on_cursor_changed()

    # -------------------------------------------------------------------------
    # Search & Replace Engine
    # -------------------------------------------------------------------------
    def find_text(self, query: str, match_case: bool, whole_words: bool, backward: bool = False) -> Tuple[int, int]:
        """
        Searches for query in the document. Returns (current_match_index, total_matches).
        """
        if not query:
            return 0, 0

        flags = QTextDocument.FindFlags()
        if match_case:
            flags |= QTextDocument.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindWholeWords
        if backward:
            flags |= QTextDocument.FindBackward

        found = self.find(query, flags)

        # If not found, wrap around document
        if not found:
            cursor = self.textCursor()
            if backward:
                cursor.movePosition(QTextCursor.End)
            else:
                cursor.movePosition(QTextCursor.Start)
            self.setTextCursor(cursor)
            found = self.find(query, flags)

        total, current = self._count_matches(query, match_case, whole_words)
        return current, total

    def replace_text(self, query: str, replacement: str, match_case: bool, whole_words: bool) -> Tuple[int, int]:
        cursor = self.textCursor()
        if cursor.hasSelection():
            sel_text = cursor.selectedText()
            matches = (sel_text == query) if match_case else (sel_text.lower() == query.lower())
            if matches:
                cursor.insertText(replacement)

        return self.find_text(query, match_case, whole_words, backward=False)

    def replace_all(self, query: str, replacement: str, match_case: bool, whole_words: bool) -> int:
        if not query:
            return 0

        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.movePosition(QTextCursor.Start)
        self.setTextCursor(cursor)

        flags = QTextDocument.FindFlags()
        if match_case:
            flags |= QTextDocument.FindCaseSensitively
        if whole_words:
            flags |= QTextDocument.FindWholeWords

        count = 0
        while self.find(query, flags):
            c = self.textCursor()
            c.insertText(replacement)
            count += 1

        cursor.endEditBlock()
        return count

    def _count_matches(self, query: str, match_case: bool, whole_words: bool) -> Tuple[int, int]:
        text = self.toPlainText()
        if not query or not text:
            return 0, 0

        import re
        flags = 0 if match_case else re.IGNORECASE
        pattern = re.escape(query)
        if whole_words:
            pattern = rf"\b{pattern}\b"

        try:
            matches = list(re.finditer(pattern, text, flags=flags))
            total = len(matches)
            if total == 0:
                return 0, 0

            cur_pos = self.textCursor().position()
            cur_idx = 1
            for i, m in enumerate(matches, 1):
                if m.start() <= cur_pos <= m.end() or cur_pos <= m.end():
                    cur_idx = i
                    break
            return total, cur_idx
        except Exception:
            return 0, 0

    # -------------------------------------------------------------------------
    # Drag and Drop
    # -------------------------------------------------------------------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls():
            urls = e.mimeData().urls()
            if urls:
                path = Path(urls[0].toLocalFile())
                if path.exists() and path.is_file():
                    self.file_dropped.emit(path)
                    e.acceptProposedAction()
                    return
        super().dropEvent(e)

    # -------------------------------------------------------------------------
    # Context Menu (Vitre Frosted Glass & Acrylic)
    # -------------------------------------------------------------------------
    def contextMenuEvent(self, event):
        from src.vitre_ui.controls.menu import VitreMenu
        from src.vitre_ui.core.svgicons import SvgIconHelper

        theme = getattr(self, "theme", None)
        if not theme:
            curr = self.parent()
            while curr:
                if hasattr(curr, "theme") and curr.theme:
                    theme = curr.theme
                    break
                curr = curr.parent()

        if not theme:
            try:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.core.theme import Theme
                theme = Theme(config)
            except Exception:
                theme = None

        menu = VitreMenu(theme=theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        icon_col = "#e2e8f0" if self.is_dark else "#0f172a"

        # 1. Undo
        act_undo = menu.addAction(_("Undo"), self.undo)
        act_undo.setShortcut("Ctrl+Z")
        act_undo.setIcon(SvgIconHelper.icon("undo", icon_col, 16))
        act_undo.setEnabled(self.document().isUndoAvailable())

        # 2. Redo
        act_redo = menu.addAction(_("Redo"), self.redo)
        act_redo.setShortcut("Ctrl+Shift+Z")
        act_redo.setIcon(SvgIconHelper.icon("redo", icon_col, 16))
        act_redo.setEnabled(self.document().isRedoAvailable())

        menu.addSeparator()

        # 3. Cut
        act_cut = menu.addAction(_("Cut"), self.cut)
        act_cut.setShortcut("Ctrl+X")
        act_cut.setIcon(SvgIconHelper.icon("scissors", icon_col, 16))
        act_cut.setEnabled(self.textCursor().hasSelection() and not self.isReadOnly())

        # 4. Copy
        act_copy = menu.addAction(_("Copy"), self.copy)
        act_copy.setShortcut("Ctrl+C")
        act_copy.setIcon(SvgIconHelper.icon("copy", icon_col, 16))
        act_copy.setEnabled(self.textCursor().hasSelection())

        # 5. Paste
        clipboard = QApplication.clipboard()
        can_paste = bool(clipboard.text()) and not self.isReadOnly()
        act_paste = menu.addAction(_("Paste"), self.paste)
        act_paste.setShortcut("Ctrl+V")
        act_paste.setIcon(SvgIconHelper.icon("paste", icon_col, 16))
        act_paste.setEnabled(can_paste)

        # 6. Delete
        def _delete_selected():
            tc = self.textCursor()
            if tc.hasSelection():
                tc.removeSelectedText()

        act_del = menu.addAction(_("Delete"), _delete_selected)
        act_del.setShortcut("Del")
        act_del.setIcon(SvgIconHelper.icon("trash", icon_col, 16))
        act_del.setEnabled(self.textCursor().hasSelection() and not self.isReadOnly())

        menu.addSeparator()

        # 7. Select All
        act_sel = menu.addAction(_("Select All"), self.selectAll)
        act_sel.setShortcut("Ctrl+A")
        act_sel.setIcon(SvgIconHelper.icon("check", icon_col, 16))
        act_sel.setEnabled(bool(self.toPlainText()))

        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        menu.exec(gp)
        event.accept()
