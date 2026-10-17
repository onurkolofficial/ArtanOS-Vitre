# -*- coding: utf-8 -*-
"""
Vitre Notepad - Main Window & Embedded Content Widget
Houses the acrylic tab bar, typography toolbar, find & replace bar,
stacked document pages (with live Markdown preview), and status bar.
"""

from pathlib import Path
from typing import Optional, List
import uuid

from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QFileDialog, QMessageBox, QStackedWidget
)
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent, QMouseEvent, QPainter, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur, SharedBlurProvider
from src.vitre_shell.services.cursor_service import cursor_service

from .tab_bar import NotepadTabBar
from .document_page import DocumentPage
from .toolbar import NotepadToolbar
from .find_replace import FindReplaceBar
from .status_bar import NotepadStatusBar
from .recent_manager import RecentManager
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class NotepadContentWidget(QWidget):
    """
    Core tabbed content widget for Vitre Notepad. Can run standalone or embedded
    directly inside the Vitre Shell Window Manager.
    """
    title_changed = Signal(str, str, bool)  # (app_title, file_name, is_modified)
    tab_count_changed = Signal(int)

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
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
        self._recent_manager = RecentManager.instance()
        self._untitled_counter = 0

        self._init_ui()
        self._connect_signals()

        if initial_path:
            self.open_file(initial_path)
        else:
            self.new_tab()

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

        # 1. Acrylic Tab Bar (will be attached to titlebar when available)
        self.tab_bar = NotepadTabBar(is_dark=self._is_dark, parent=self)
        self.root_layout.addWidget(self.tab_bar)

        # 2. Two-tier Menu & Formatting Toolbar
        self.toolbar = NotepadToolbar(self, is_dark=self._is_dark)
        self.root_layout.addWidget(self.toolbar)

        # 3. Find & Replace Bar (hidden by default)
        self.find_bar = FindReplaceBar(self, is_dark=self._is_dark)
        self.find_bar.setVisible(False)
        self.root_layout.addWidget(self.find_bar)

        # 4. Thin dark horizontal line separating top toolbar and text editor area
        self.header_separator = QFrame(self)
        self.header_separator.setObjectName("notepadHeaderSeparator")
        self.header_separator.setFixedHeight(1)
        self._update_header_separator_style()
        self.root_layout.addWidget(self.header_separator)

        # 5. Stacked Document Pages (Text Writing Area)
        self.stack = QStackedWidget(self)
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("background: transparent;")
        self.root_layout.addWidget(self.stack, 1)

        # 6. Bottom Status Bar
        self.status_bar = NotepadStatusBar(self, is_dark=self._is_dark)
        self.root_layout.addWidget(self.status_bar)

        # 7. Frosted glass context menu integration for inputs
        try:
            from src.vitre_shell.qvitre.menu import install_vitre_context_menu_filter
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
        self.toolbar.quit_clicked.connect(lambda: self.window().close())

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
        self.toolbar.toggle_fullscreen_clicked.connect(lambda: self.window()._toggle_fullscreen() if hasattr(self.window(), "_toggle_fullscreen") else None)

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
        self.new_tab()

    def select_tab(self, index: int):
        if not (0 <= index < self.stack.count()):
            return

        self.stack.setCurrentIndex(index)
        self.tab_bar.set_current_index(index)
        page = self.current_page
        if not page:
            return

        # Synchronize toolbar and status bar with active tab state
        is_md = page.is_markdown
        self.status_bar.set_file_format(page.get_file_format_label())
        self.status_bar.set_encoding("UTF-8")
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
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            _("Open Document"),
            initial_dir,
            _("All Supported Files (*.txt *.md *.markdown *.log *.note);;Text Files (*.txt);;Markdown Files (*.md *.markdown);;All Files (*)")
        )
        if file_path:
            self.open_file(Path(file_path))

    def open_file(self, path: Path):
        p = Path(path).resolve()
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
            self._recent_manager.add_file(p)
            self.select_tab(self.stack.indexOf(cur))
            return

        # Open in new tab
        new_p = self.new_tab(file_path=p)
        self._recent_manager.add_file(p)

    def save_file(self) -> bool:
        if self.current_page:
            success = self.current_page.save_file()
            if success and self.current_page.current_path:
                self._recent_manager.add_file(self.current_page.current_path)
            return success
        return False

    def save_file_as(self) -> bool:
        if self.current_page:
            success = self.current_page.save_file_as()
            if success and self.current_page.current_path:
                self._recent_manager.add_file(self.current_page.current_path)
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
        reply = QMessageBox.question(
            self,
            _("Save Changes?"),
            f"{_('Do you want to save changes to')} '{doc_name}'?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save
        )
        if reply == QMessageBox.Save:
            return page.save_file()
        elif reply == QMessageBox.Discard:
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
            QMessageBox.information(self, _("Replace All"), f"{count} {_('replacements made')}.")
            self.find_bar.set_match_status(0, 0)


# =============================================================================
# Standalone Title Bar & Window
# =============================================================================
class _NotepadTitleBar(QFrame):
    """Draggable acrylic titlebar for standalone Vitre Notepad window."""
    def __init__(self, window: "VitreNotepadWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(38)
        self.setObjectName("notepadTitleBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#notepadTitleBar {
                background: rgba(11, 15, 25, 0.75);
                border-bottom: 1px solid rgba(56, 189, 248, 0.20);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.20);
                border-color: rgba(255, 255, 255, 0.35);
            }
            QPushButton:pressed {
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 8, 0)
        lay.setSpacing(8)

        # Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("notepad", "#38bdf8", 16))
        lay.addWidget(self.icon_lbl)

        # Title
        self.title_lbl = QLabel(_("Notepad"), self)
        self.title_lbl.setStyleSheet("font-weight: 700; color: #f8fafc;")
        lay.addWidget(self.title_lbl)

        self.file_lbl = QLabel("", self)
        self.file_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        lay.addWidget(self.file_lbl)

        self.lay = lay

        # Window controls
        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.window.showMinimized)
        lay.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = QPushButton(self)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self.window._toggle_maximize)
        lay.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }
            QPushButton:pressed {
                background: #dc2626;
                border-color: #b91c1c;
            }
        """)
        self.btn_close.clicked.connect(self.window.close)
        lay.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self._drag_pos = None

    def setup_tabbed_header(self, tab_bar_widget: QWidget):
        """
        Reconfigures titlebar for tabbed applications (matching Vitre Files/Terminal):
        [Icon] [TabBar (stretch)] [Min] [Max] [Close]
        """
        self.lay.removeWidget(self.title_lbl)
        self.lay.removeWidget(self.file_lbl)
        self.title_lbl.hide()
        self.file_lbl.hide()
        tab_bar_widget.setParent(self)
        if hasattr(tab_bar_widget, "set_window_handler"):
            tab_bar_widget.set_window_handler(self)

        idx = self.lay.indexOf(self.btn_min)
        if idx >= 0:
            self.lay.insertWidget(idx, tab_bar_widget, 1)
        else:
            self.lay.addWidget(tab_bar_widget, 1)

    # Event delegation helpers for tab bar embedded in titlebar
    def handle_titlebar_mouse_press(self, event: QMouseEvent):
        self.mousePressEvent(event)

    def handle_titlebar_mouse_move(self, event: QMouseEvent):
        self.mouseMoveEvent(event)

    def handle_titlebar_mouse_release(self, event: QMouseEvent):
        self.mouseReleaseEvent(event)

    def handle_titlebar_double_click(self, event: QMouseEvent):
        self.mouseDoubleClickEvent(event)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def set_maximized(self, is_max: bool):
        rad = "0px" if is_max else "12px"
        self.setStyleSheet(f"""
            QFrame#notepadTitleBar {{
                background: rgba(11, 15, 25, 0.75);
                border-bottom: 1px solid rgba(56, 189, 248, 0.20);
                border-top-left-radius: {rad};
                border-top-right-radius: {rad};
            }}
            QLabel {{
                color: #e2e8f0;
                font-size: 12px;
            }}
            QPushButton {{
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.20);
                border-color: rgba(255, 255, 255, 0.35);
            }}
            QPushButton:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
        """)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            e.accept()


class VitreNotepadWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone desktop window hosting _NotepadTitleBar and NotepadContentWidget.
    """
    def __init__(self, initial_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Notepad") + " - Artan Linux")
        self.setMinimumSize(820, 560)
        self.resize(1000, 680)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        self._is_maximized = False
        self._normal_geometry = QRect()

        self._init_ui(initial_path)
        self._setup_shortcuts()
        # Shared QVitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def _init_ui(self, initial_path: Optional[Path]):
        central = QWidget(self)
        central.setObjectName("notepadCentralWidget")
        central.setStyleSheet("QWidget#notepadCentralWidget { background: transparent; }")

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.titlebar = _NotepadTitleBar(self, central)
        layout.addWidget(self.titlebar)

        # Tabbed Content Widget
        self.content_widget = NotepadContentWidget(initial_path=initial_path, parent=central)
        self.content_widget.title_changed.connect(self._on_title_changed)
        layout.addWidget(self.content_widget, 1)

        # Attach tab bar directly to titlebar (Vitre Files style)
        self.content_widget.attach_to_titlebar(self.titlebar)

    def _setup_shortcuts(self):
        cw = self.content_widget

        # Tabs shortcuts
        QShortcut(QKeySequence("Ctrl+T"), self, cw.new_tab)
        QShortcut(QKeySequence("Ctrl+W"), self, cw.close_tab)
        QShortcut(QKeySequence("Ctrl+Tab"), self, cw.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, cw.prev_tab)
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, cw.next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, cw.prev_tab)

        # File & Edit shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self, cw.new_tab)
        QShortcut(QKeySequence("Ctrl+O"), self, cw.prompt_open_file)
        QShortcut(QKeySequence("Ctrl+S"), self, cw.save_file)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, cw.save_file_as)
        QShortcut(QKeySequence("Ctrl+F"), self, cw.show_find_bar)
        QShortcut(QKeySequence("Ctrl+H"), self, cw.show_replace_bar)

        # Formatting
        QShortcut(QKeySequence("Ctrl+B"), self, lambda: cw.current_page.editor.set_bold(not cw.toolbar.btn_bold.isChecked()) if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+I"), self, lambda: cw.current_page.editor.set_italic(not cw.toolbar.btn_italic.isChecked()) if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+U"), self, lambda: cw.current_page.editor.set_underline(not cw.toolbar.btn_underline.isChecked()) if cw.current_page else None)

        # Zoom
        QShortcut(QKeySequence("Ctrl+="), self, lambda: cw.current_page.editor.zoom_in() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl++"), self, lambda: cw.current_page.editor.zoom_in() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: cw.current_page.editor.zoom_out() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+0"), self, lambda: cw.current_page.editor.zoom_reset() if cw.current_page else None)
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)

    def _on_title_changed(self, app_title: str, file_name: str, is_modified: bool):
        mod_prefix = "* " if is_modified else ""
        self.titlebar.title_lbl.setText(app_title)
        if file_name:
            self.titlebar.file_lbl.setText(f"—  {mod_prefix}{file_name}")
            self.setWindowTitle(f"{mod_prefix}{file_name} - {app_title} - Artan Linux")
        else:
            self.titlebar.file_lbl.setText("")
            self.setWindowTitle(f"{app_title} - Artan Linux")

    def showEvent(self, event):
        super().showEvent(event)
        try:
            enable_window_blur(self, "vitre-notepad")
        except Exception:
            pass
        self.update()

    def moveEvent(self, event):
        super().moveEvent(event)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._is_maximized:
            self._normal_geometry = self.geometry()
        self.update()


    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.titlebar.setVisible(True)
        else:
            self.showFullScreen()
            self.titlebar.setVisible(False)

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())
        self.update()

    def closeEvent(self, event: QCloseEvent):
        if self.content_widget._confirm_save_if_modified():
            event.accept()
        else:
            event.ignore()


def create_notepad_widget(initial_path: Optional[Path] = None, theme=None) -> NotepadContentWidget:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return NotepadContentWidget(initial_path=initial_path, theme=theme)
