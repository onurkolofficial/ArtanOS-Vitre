# -*- coding: utf-8 -*-
"""
Vitre Notepad - Main Content View (NotepadMainView / NotepadContentWidget)
Integrates tab bar, two-tier toolbar, find & replace bar,
stacked document pages, and status bar into a cohesive MVVM view.
"""

from pathlib import Path
from typing import Optional, List, Union
import uuid

from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget
)
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent, QKeyEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreTheme, VitrePalette, VitreMessageBox, VitreFileDialog
from .settings_view import NotepadSettingsView
from src.vitre_notepad.controllers.notepad_controller import NotepadController
from src.vitre_notepad.layouts.tab_bar import NotepadTabBar
from src.vitre_notepad.layouts.document_page import DocumentPage
from src.vitre_notepad.layouts.toolbar import NotepadToolbar
from src.vitre_notepad.layouts.find_replace import FindReplaceBar
from src.vitre_notepad.layouts.status_bar import NotepadStatusBar
from src.vitre_notepad.data.storage.recent_storage import RecentStorage


class NotepadMainView(QWidget):
    """
    Core tabbed content widget for Vitre Notepad. Can run standalone or embedded
    directly inside the Vitre Shell Window Manager.
    """
    title_changed = Signal(str, str, bool)  # (app_title, file_name, is_modified)
    tab_count_changed = Signal(int)

    def __init__(
        self,
        initial_path: Optional[Union[Path, str]] = None,
        theme=None,
        parent=None,
        controller: Optional[NotepadController] = None,
        as_admin: Optional[bool] = None,
    ):
        super().__init__(parent)
        self.theme = theme or VitreTheme.current()
        self.controller = controller or NotepadController(self)
        self.is_admin = bool(as_admin)
        self.setObjectName("notepadContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QWidget#notepadContentWidget { background: transparent; }")
        self.setAcceptDrops(True)
        self.has_internal_scroll = True
        self.setProperty("has_internal_scroll", True)
        self.setProperty("no_drag_scroll", True)
        self.setMinimumWidth(540)
        self.setMinimumHeight(380)

        self._is_dark: bool = True
        self._detect_theme()
        self._recent_storage = RecentStorage.instance()
        self._untitled_counter = 0

        self._init_ui()
        self._connect_signals()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        if initial_path:
            self.open_file(initial_path)
        if self.stack.count() == 0:
            self.new_tab()

    def apply_palette(self, palette):
        override = self.settings_view.get_theme_override() if hasattr(self, "settings_view") else "system"
        if override == "dark":
            effective_pal = VitreTheme.palette(is_dark=True)
            is_dark = True
        elif override == "light":
            effective_pal = VitreTheme.palette(is_dark=False)
            is_dark = False
        else:
            effective_pal = palette
            is_dark = getattr(effective_pal, "is_dark", True)
            if callable(is_dark):
                is_dark = is_dark()

        self.apply_theme(bool(is_dark))
        if hasattr(self, "settings_view") and self.settings_view:
            self.settings_view.apply_palette(effective_pal)

    def _on_theme_override_changed(self, mode_key: str):
        if mode_key == "dark":
            pal = VitreTheme.palette(is_dark=True)
        elif mode_key == "light":
            pal = VitreTheme.palette(is_dark=False)
        else:
            pal = VitreTheme.current()
        self.apply_palette(pal)

    def closeEvent(self, event: QCloseEvent):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _detect_theme(self):
        try:
            from src.vitre_shell.core.config import config
            mode = config.get("theme.mode", "dark")
            self._is_dark = (mode == "dark")
        except Exception:
            self._is_dark = True

    def _init_ui(self):
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QWidget#notepadContentWidget { background: transparent; }")
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # 1. Acrylic Tab Bar (can be attached to titlebar when available)
        self.tab_bar = NotepadTabBar(is_dark=self._is_dark, parent=self)
        self.root_layout.addWidget(self.tab_bar)

        # 2. Two-tier Menu & Formatting Toolbar
        self.toolbar = NotepadToolbar(self, is_dark=self._is_dark)
        self.root_layout.addWidget(self.toolbar)

        # 3. Content Stack (swapping between Document Editor and Settings)
        self.content_stack = QStackedWidget(self)
        self.content_stack.setObjectName("notepadContentStack")
        self.content_stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.content_stack.setStyleSheet("background: transparent;")

        # Page 0: Document Editor Container
        self.editor_page = QWidget(self.content_stack)
        self.editor_page.setObjectName("notepadEditorPage")
        editor_lay = QVBoxLayout(self.editor_page)
        editor_lay.setContentsMargins(0, 0, 0, 0)
        editor_lay.setSpacing(0)

        # Find & Replace Bar (hidden by default)
        self.find_bar = FindReplaceBar(self, is_dark=self._is_dark)
        self.find_bar.setVisible(False)
        editor_lay.addWidget(self.find_bar)

        # Thin dark horizontal line separating top toolbar and text editor area
        self.header_separator = QFrame(self.editor_page)
        self.header_separator.setObjectName("notepadHeaderSeparator")
        self.header_separator.setFixedHeight(1)
        self._update_header_separator_style()
        editor_lay.addWidget(self.header_separator)

        # Stacked Document Pages (Text Writing Area)
        self.stack = QStackedWidget(self.editor_page)
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("background: transparent;")
        editor_lay.addWidget(self.stack, 1)

        # Bottom Status Bar
        self.status_bar = NotepadStatusBar(self, is_dark=self._is_dark)
        editor_lay.addWidget(self.status_bar)

        self.content_stack.addWidget(self.editor_page)

        # Page 1: Inline Settings View
        self.settings_view = NotepadSettingsView(parent=self.content_stack)
        self.settings_view.back_requested.connect(self.show_editor)
        self.settings_view.theme_override_changed.connect(self._on_theme_override_changed)
        self.settings_view.word_wrap_changed.connect(self._on_settings_word_wrap_changed)
        self.settings_view.font_size_changed.connect(self._on_settings_font_size_changed)
        self.content_stack.addWidget(self.settings_view)

        self.root_layout.addWidget(self.content_stack, 1)

        # Frosted glass context menu integration for inputs
        try:
            from src.vitre_ui.controls.menu import install_vitre_context_menu_filter
            install_vitre_context_menu_filter()
        except Exception:
            pass

    def _update_header_separator_style(self):
        if hasattr(self, "header_separator") and self.header_separator:
            sep_col = "rgba(0, 0, 0, 0.65)" if self._is_dark else "rgba(0, 0, 0, 0.15)"
            self.header_separator.setStyleSheet(
                f"QFrame#notepadHeaderSeparator {{ background-color: {sep_col}; border: none; min-height: 1px; max-height: 1px; }}"
            )

    def apply_theme(self, is_dark: bool):
        self._is_dark = is_dark
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.apply_theme(is_dark)
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.tab_bar.apply_theme(is_dark)
        if hasattr(self, "status_bar") and self.status_bar:
            self.status_bar.apply_theme(is_dark)
        if hasattr(self, "find_bar") and self.find_bar:
            self.find_bar.apply_theme(is_dark)
        self._update_header_separator_style()
        if hasattr(self, "stack") and self.stack:
            for i in range(self.stack.count()):
                page = self.stack.widget(i)
                if hasattr(page, "apply_theme"):
                    page.apply_theme(is_dark)

    def attach_to_titlebar(self, titlebar):
        """Attaches notepad tab bar to host titlebar (Files/Terminal style)."""
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.root_layout.removeWidget(self.tab_bar)
            if hasattr(titlebar, "setup_tabbed_header"):
                titlebar.setup_tabbed_header(self.tab_bar)
            elif hasattr(titlebar, "header_actions_layout"):
                titlebar.header_actions_layout.addWidget(self.tab_bar, 1)

    def _connect_signals(self):
        # Tab bar signals
        self.tab_bar.tab_selected.connect(self.select_tab)
        self.tab_bar.tab_close_requested.connect(self.close_tab)
        self.tab_bar.new_tab_requested.connect(self.new_tab)

        # Toolbar -> Document Actions
        self.toolbar.new_clicked.connect(self.new_tab)
        self.toolbar.open_clicked.connect(self.prompt_open_file)
        self.toolbar.save_clicked.connect(self.save_file)
        self.toolbar.save_as_clicked.connect(self.save_file_as)
        self.toolbar.export_clicked.connect(self.export_file)
        self.toolbar.close_tab_clicked.connect(lambda: self.close_tab(self.tab_bar.current_index()))
        self.toolbar.quit_clicked.connect(lambda: self.window().close() if self.window() else None)

        self.toolbar.undo_clicked.connect(lambda: self.current_page.editor.undo() if self.current_page else None)
        self.toolbar.redo_clicked.connect(lambda: self.current_page.editor.redo() if self.current_page else None)
        self.toolbar.cut_clicked.connect(lambda: self.current_page.editor.cut() if self.current_page else None)
        self.toolbar.copy_clicked.connect(lambda: self.current_page.editor.copy() if self.current_page else None)
        self.toolbar.paste_clicked.connect(lambda: self.current_page.editor.paste() if self.current_page else None)
        self.toolbar.select_all_clicked.connect(lambda: self.current_page.editor.selectAll() if self.current_page else None)
        self.toolbar.find_clicked.connect(self.show_find_bar)

        self.toolbar.zoom_in_clicked.connect(lambda: self.current_page.editor.zoom_in() if self.current_page else None)
        self.toolbar.zoom_out_clicked.connect(lambda: self.current_page.editor.zoom_out() if self.current_page else None)
        self.toolbar.zoom_reset_clicked.connect(lambda: self.current_page.editor.zoom_reset() if self.current_page else None)
        self.toolbar.toggle_fullscreen_clicked.connect(
            lambda: self.window()._toggle_fullscreen() if hasattr(self.window(), "_toggle_fullscreen") else None
        )

        # Toolbar formatting
        self.toolbar.bold_toggled.connect(lambda b: self.current_page.editor.set_bold(b) if self.current_page else None)
        self.toolbar.italic_toggled.connect(lambda i: self.current_page.editor.set_italic(i) if self.current_page else None)
        self.toolbar.underline_toggled.connect(lambda u: self.current_page.editor.set_underline(u) if self.current_page else None)
        self.toolbar.strike_toggled.connect(lambda s: self.current_page.editor.set_strikethrough(s) if self.current_page else None)
        self.toolbar.font_family_changed.connect(lambda f: self.current_page.editor.set_font_family(f) if self.current_page else None)
        self.toolbar.font_size_changed.connect(lambda sz: self.current_page.editor.set_font_size(sz) if self.current_page else None)
        self.toolbar.text_color_changed.connect(lambda c: self.current_page.editor.set_text_color(c) if self.current_page else None)
        self.toolbar.highlight_color_changed.connect(lambda c: self.current_page.editor.set_highlight_color(c) if self.current_page else None)
        self.toolbar.clear_format_clicked.connect(lambda: self.current_page.editor.clear_formatting() if self.current_page else None)

        self.toolbar.align_changed.connect(lambda a: self.current_page.editor.set_text_alignment(a) if self.current_page else None)
        self.toolbar.bullet_list_clicked.connect(lambda: self.current_page.editor.insert_bullet_list() if self.current_page else None)
        self.toolbar.number_list_clicked.connect(lambda: self.current_page.editor.insert_numbered_list() if self.current_page else None)

        self.toolbar.wrap_toggled.connect(lambda w: self.current_page.editor.toggle_word_wrap(w) if self.current_page else None)
        self.toolbar.markdown_preview_toggled.connect(self.toggle_markdown_preview)

        # Status bar zoom reset
        self.status_bar.zoom_reset_requested.connect(lambda: self.current_page.editor.zoom_reset() if self.current_page else None)

        # Find & Replace signals
        self.find_bar.find_next.connect(self._do_find_next)
        self.find_bar.find_prev.connect(self._do_find_prev)
        self.find_bar.replace_one.connect(self._do_replace_one)
        self.find_bar.replace_all.connect(self._do_replace_all)

        # Settings signal
        self.toolbar.settings_clicked.connect(self.toggle_settings)

    # -------------------------------------------------------------------------
    # Inline View Swapping
    # -------------------------------------------------------------------------
    def show_settings(self):
        """Switches inline view to Settings."""
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.hide()
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.tab_bar.hide()
        self.content_stack.setCurrentWidget(self.settings_view)

    def show_editor(self):
        """Swaps inline view back to Document Editor."""
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.tab_bar.show()
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.show()
        self.content_stack.setCurrentWidget(self.editor_page)

    def _on_settings_word_wrap_changed(self, enabled: bool):
        if hasattr(self, "toolbar") and hasattr(self.toolbar, "btn_wrap"):
            self.toolbar.btn_wrap.setChecked(enabled)
        if hasattr(self, "stack") and self.stack:
            for i in range(self.stack.count()):
                page = self.stack.widget(i)
                if hasattr(page, "editor") and hasattr(page.editor, "toggle_word_wrap"):
                    page.editor.toggle_word_wrap(enabled)

    def _on_settings_font_size_changed(self, size: int):
        if hasattr(self, "toolbar") and hasattr(self.toolbar, "set_font_size"):
            self.toolbar.set_font_size(size)
        if hasattr(self, "stack") and self.stack:
            for i in range(self.stack.count()):
                page = self.stack.widget(i)
                if hasattr(page, "editor") and hasattr(page.editor, "set_font_size"):
                    page.editor.set_font_size(size)

    def toggle_settings(self):
        """Toggles between Document Editor and Settings views."""
        if self.is_settings_open():
            self.show_editor()
        else:
            self.show_settings()

    def is_settings_open(self) -> bool:
        """Returns True if settings view is currently active."""
        return self.content_stack.currentWidget() == self.settings_view

    def keyPressEvent(self, event: QKeyEvent):
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_Comma:
            self.toggle_settings()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and hasattr(self, "content_stack") and self.is_settings_open():
            self.show_editor()
            event.accept()
            return
        super().keyPressEvent(event)

    # -------------------------------------------------------------------------
    # Tab Management
    # -------------------------------------------------------------------------
    @property
    def current_page(self) -> Optional[DocumentPage]:
        return self.stack.currentWidget()

    # Pass-through properties for backward compatibility with single-tab tests/code
    @property
    def editor(self):
        return self.current_page.editor if self.current_page else None

    @property
    def preview(self):
        return self.current_page.preview if self.current_page else None

    @property
    def _current_path(self) -> Optional[Path]:
        return self.current_page.current_path if self.current_page else None

    @property
    def _is_modified(self) -> bool:
        return self.current_page.is_modified if self.current_page else False

    def new_tab(self, file_path: Optional[Path] = None, title: Optional[str] = None) -> DocumentPage:
        """Creates and appends a new document tab."""
        self._untitled_counter += 1
        default_title = title or (file_path.name if file_path else f"{_('Untitled')}.txt")
        tab_id = str(uuid.uuid4())

        page = DocumentPage(file_path=file_path, is_dark=self._is_dark, parent=self.stack)
        if hasattr(self, "settings_view") and self.settings_view and hasattr(self.settings_view, "_settings"):
            wrap = self.settings_view._settings.get("editor.word_wrap", True)
            page.editor.toggle_word_wrap(wrap)
            size = self.settings_view._settings.get("editor.font_size", 12)
            page.editor.set_font_size(size)

        idx = self.tab_bar.add_tab(
            tab_id=tab_id,
            title=default_title,
            is_markdown=(file_path.suffix.lower() in (".md", ".markdown")) if file_path else False
        )
        self.stack.addWidget(page)

        # Connect page signals
        page.title_updated.connect(lambda t, m, md, p=page: self._on_page_title_updated(p, t, m, md))
        page.cursor_info_changed.connect(lambda l, c, w, ch, s, p=page: self._on_page_cursor_changed(p, l, c, w, ch, s))
        page.format_state_changed.connect(lambda b, i, u, s, fam, sz, p=page: self._on_page_format_changed(p, b, i, u, s, fam, sz))
        page.zoom_changed.connect(lambda z, p=page: self._on_page_zoom_changed(p, z))
        page.editor.file_dropped.connect(self.open_file)

        self.select_tab(idx)
        self.tab_count_changed.emit(self.tab_bar.count())
        return page

    def new_file(self):
        """Backward compatibility alias for new tab."""
        return self.new_tab()

    def select_tab(self, index: int):
        if not (0 <= index < self.stack.count()):
            return

        self.stack.setCurrentIndex(index)
        self.tab_bar.set_current_index(index)
        page = self.current_page
        if not page:
            return

        # Synchronize toolbar and status bar with active tab state
        self.status_bar.set_file_format(page.get_file_format_label())
        self.status_bar.set_encoding(page.encoding)
        self.toolbar.set_markdown_active(not page.preview.isHidden())

        # Trigger cursor and title updates
        page.editor._on_cursor_changed()
        self._update_app_title(page)

        page.editor.setFocus()

    def close_tab(self, index: Optional[int] = None) -> bool:
        if index is None:
            index = self.tab_bar.current_index()

        if not (0 <= index < self.stack.count()):
            return False

        page: DocumentPage = self.stack.widget(index)
        if not self._confirm_save_page(page):
            return False  # Cancelled by user

        # Remove from UI
        self.tab_bar.remove_tab(index)
        self.stack.removeWidget(page)
        page.deleteLater()

        # If all tabs are closed, create a fresh blank tab
        if self.stack.count() == 0:
            self.new_tab()
        else:
            new_idx = min(index, self.stack.count() - 1)
            self.select_tab(new_idx)

        self.tab_count_changed.emit(self.tab_bar.count())
        return True

    def next_tab(self):
        count = self.tab_bar.count()
        if count > 1:
            next_idx = (self.tab_bar.current_index() + 1) % count
            self.select_tab(next_idx)

    def prev_tab(self):
        count = self.tab_bar.count()
        if count > 1:
            prev_idx = (self.tab_bar.current_index() - 1) % count
            self.select_tab(prev_idx)

    def _on_page_title_updated(self, page: DocumentPage, title: str, is_modified: bool, is_markdown: bool):
        idx = self.stack.indexOf(page)
        if idx >= 0:
            self.tab_bar.set_tab_title(idx, title, is_markdown=is_markdown)
            self.tab_bar.set_tab_modified(idx, is_modified)
            if page == self.current_page:
                self._update_app_title(page)

    def _on_page_cursor_changed(self, page: DocumentPage, line: int, col: int, words: int, chars: int, sel_chars: int):
        if page == self.current_page:
            self.status_bar.update_cursor_pos(line, col)
            self.status_bar.update_counts(words, chars, sel_chars)

    def _on_page_format_changed(self, page: DocumentPage, bold: bool, italic: bool, underline: bool, strike: bool, family: str, size: int):
        if page == self.current_page:
            self.toolbar.set_formatting_state(bold, italic, underline, strike)
            self.toolbar.set_font_family(family)
            self.toolbar.set_font_size(size)

    def _on_page_zoom_changed(self, page: DocumentPage, zoom: int):
        if page == self.current_page:
            self.status_bar.set_zoom(zoom)

    def _update_app_title(self, page: Optional[DocumentPage] = None):
        target = page or self.current_page
        if not target:
            return
        file_name = target.get_display_title()
        app_title = _("Notepad")
        self.title_changed.emit(app_title, file_name, target.is_modified)

    # -------------------------------------------------------------------------
    # File Operations
    # -------------------------------------------------------------------------
    def prompt_open_file(self):
        cur = self.current_page
        initial_dir = str(cur.current_path.parent) if (cur and cur.current_path) else str(Path.home())
        file_path, selected_filter = VitreFileDialog.getOpenFileName(
            self,
            _("Open Document"),
            initial_dir,
            _("All Supported Files (*.txt *.md *.markdown *.log *.note);;Text Files (*.txt);;Markdown Files (*.md *.markdown);;All Files (*)")
        )
        if file_path:
            self.open_file(file_path)

    def open_file(self, path: Union[Path, str]):
        if not path:
            return
        clean_path = str(path).strip("'\"")
        p = Path(clean_path).resolve()
        if not p.exists() or not p.is_file():
            return

        # Check if already open in another tab
        for idx in range(self.stack.count()):
            page: DocumentPage = self.stack.widget(idx)
            if page.current_path and page.current_path.resolve() == p:
                self.select_tab(idx)
                return

        # Reuse current tab if empty and untouched
        cur = self.current_page
        if cur and cur.current_path is None and not cur.is_modified and not cur.editor.toPlainText().strip():
            cur.load_file(p)
            self._recent_storage.add_file(p)
            self.select_tab(self.stack.indexOf(cur))
            return

        # Open in new tab
        new_p = self.new_tab(file_path=p)
        self._recent_storage.add_file(p)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                p = Path(url.toLocalFile())
                if p.is_file():
                    self.open_file(p)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def save_file(self) -> bool:
        if self.current_page:
            success = self.current_page.save_file()
            if success and self.current_page.current_path:
                self._recent_storage.add_file(self.current_page.current_path)
            return success
        return False

    def save_file_as(self) -> bool:
        if self.current_page:
            success = self.current_page.save_file_as()
            if success and self.current_page.current_path:
                self._recent_storage.add_file(self.current_page.current_path)
            return success
        return False

    def export_file(self, fmt: str):
        if self.current_page:
            self.current_page.export_file(fmt)

    def _confirm_save_page(self, page: DocumentPage) -> bool:
        """Prompts user to save page if modified. Returns False if cancelled."""
        if not page.is_modified:
            return True

        doc_name = page.get_display_title()
        reply = VitreMessageBox.save_discard_cancel(
            parent=self,
            doc_name=doc_name
        )
        if reply == VitreMessageBox.Save:
            return page.save_file()
        elif reply == VitreMessageBox.Discard:
            return True
        return False

    def _confirm_save_if_modified(self) -> bool:
        """Prompts save for all modified tabs before closing."""
        for idx in range(self.stack.count()):
            page: DocumentPage = self.stack.widget(idx)
            if page.is_modified:
                self.select_tab(idx)
                if not self._confirm_save_page(page):
                    return False
        return True

    # -------------------------------------------------------------------------
    # Markdown & Formatting Toggles
    # -------------------------------------------------------------------------
    def toggle_markdown_preview(self, show: Optional[bool] = None):
        if self.current_page:
            is_vis = self.current_page.toggle_markdown_preview(show)
            self.toolbar.set_markdown_active(is_vis)

    # -------------------------------------------------------------------------
    # Find & Replace
    # -------------------------------------------------------------------------
    def show_find_bar(self):
        if self.current_page:
            sel_text = self.current_page.editor.textCursor().selectedText()
            self.find_bar.show_find(sel_text)

    def show_replace_bar(self):
        if self.current_page:
            sel_text = self.current_page.editor.textCursor().selectedText()
            self.find_bar.show_replace(sel_text)

    def _do_find_next(self, query: str, match_case: bool, whole_words: bool):
        if self.current_page:
            cur, tot = self.current_page.editor.find_text(query, match_case, whole_words, backward=False)
            self.find_bar.set_match_status(cur, tot)

    def _do_find_prev(self, query: str, match_case: bool, whole_words: bool):
        if self.current_page:
            cur, tot = self.current_page.editor.find_text(query, match_case, whole_words, backward=True)
            self.find_bar.set_match_status(cur, tot)

    def _do_replace_one(self, query: str, repl: str, match_case: bool, whole_words: bool):
        if self.current_page:
            cur, tot = self.current_page.editor.replace_text(query, repl, match_case, whole_words)
            self.find_bar.set_match_status(cur, tot)

    def _do_replace_all(self, query: str, repl: str, match_case: bool, whole_words: bool):
        if self.current_page:
            count = self.current_page.editor.replace_all(query, repl, match_case, whole_words)
            VitreMessageBox.information(self, _("Replace All"), f"{count} {_('replacements made')}.")
            self.find_bar.set_match_status(0, 0)


NotepadContentWidget = NotepadMainView

__all__ = ["NotepadMainView", "NotepadContentWidget"]