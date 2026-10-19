"""
Vitre Terminal - Terminal Canvas & Interactive Widget
Renders monospace terminal buffer, processes user input, handles selection and search.
"""

import re
import html
from typing import Optional, Tuple, List
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollBar, QLineEdit,
    QPushButton, QLabel, QMenu, QApplication, QToolTip
)
from PySide6.QtCore import Qt, QRect, QPoint, QSize, QTimer, Signal, QUrl, QEvent
from PySide6.QtGui import (
    QPainter, QFont, QFontMetrics, QColor, QPen, QBrush,
    QKeyEvent, QMouseEvent, QWheelEvent, QClipboard, QCursor, QDesktopServices
)

from src.vitre_terminal.config import terminal_config
from src.vitre_terminal.themes import ThemeResolver
from src.vitre_terminal.pty_session import PtySession
from src.vitre_terminal.vt_parser import TerminalBuffer, VtParser, TerminalChar, TerminalLine
from src.vitre_terminal.icon_helper import IconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_locales import _


URL_REGEX = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+")


class TerminalSearchBar(QWidget):
    """Integrated search bar overlay for filtering terminal text."""
    find_next = Signal(str, bool)  # query, match_case
    find_prev = Signal(str, bool)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setStyleSheet("""
            QWidget {
                background: rgba(15, 23, 42, 0.95);
                border-bottom: 1px solid rgba(56, 189, 248, 0.3);
                color: #e2e8f0;
                font-family: 'Inter', 'Segoe UI', -apple-system, sans-serif;
            }
            QLineEdit {
                background: rgba(30, 41, 59, 0.8);
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 4px;
                padding: 4px 8px;
                color: #f8fafc;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #38bdf8;
            }
            QPushButton {
                background: rgba(30, 41, 59, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 4px;
                color: #e2e8f0;
                padding: 2px 4px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.2);
                border-color: rgba(56, 189, 248, 0.5);
                color: #38bdf8;
            }
            QLabel {
                color: #94a3b8;
                font-size: 11px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(IconHelper.pixmap("search", "#38bdf8", 14))
        self.icon_lbl.setFixedSize(16, 16)
        layout.addWidget(self.icon_lbl)

        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText(_("Search in terminal..."))
        self.input_edit.returnPressed.connect(self._on_search_next)
        self.input_edit.textChanged.connect(self._on_search_next)
        layout.addWidget(self.input_edit, 1)

        self.count_lbl = QLabel("")
        layout.addWidget(self.count_lbl)

        self.prev_btn = QPushButton()
        self.prev_btn.setIcon(IconHelper.icon("chevron_up", "#e2e8f0", 12))
        self.prev_btn.setIconSize(QSize(12, 12))
        self.prev_btn.setToolTip(_("Previous Match (Shift+Enter)"))
        self.prev_btn.setFixedWidth(28)
        self.prev_btn.clicked.connect(self._on_search_prev)
        layout.addWidget(self.prev_btn)

        self.next_btn = QPushButton()
        self.next_btn.setIcon(IconHelper.icon("chevron_down", "#e2e8f0", 12))
        self.next_btn.setIconSize(QSize(12, 12))
        self.next_btn.setToolTip(_("Next Match (Enter)"))
        self.next_btn.setFixedWidth(28)
        self.next_btn.clicked.connect(self._on_search_next)
        layout.addWidget(self.next_btn)

        self.close_btn = QPushButton()
        self.close_btn.setIcon(IconHelper.icon("window_close", "#e2e8f0", 10))
        self.close_btn.setIconSize(QSize(10, 10))
        self.close_btn.setToolTip(_("Close Search (Esc)"))
        self.close_btn.setFixedWidth(28)
        self.close_btn.clicked.connect(self._on_close)
        layout.addWidget(self.close_btn)

        self.input_edit.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched == self.input_edit and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self._on_close()
                return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._on_close()
            event.accept()
            return
        super().keyPressEvent(event)

    def show_and_focus(self):
        self.show()
        self.input_edit.setFocus()
        self.input_edit.selectAll()

    def _on_search_next(self):
        q = self.input_edit.text()
        if q:
            self.find_next.emit(q, False)
        else:
            self.count_lbl.setText("")
            self.find_next.emit("", False)

    def _on_search_prev(self):
        q = self.input_edit.text()
        if q:
            self.find_prev.emit(q, False)
        else:
            self.count_lbl.setText("")
            self.find_next.emit("", False)

    def _on_close(self):
        self.input_edit.clear()
        self.count_lbl.setText("")
        self.hide()
        self.closed.emit()

    def update_matches(self, current: int, total: int):
        if total > 0:
            self.count_lbl.setText(f"{current} / {total}")
        else:
            self.count_lbl.setText(_("No results"))

    def retranslate_ui(self):
        """Refreshes search bar tooltips and placeholder text on language change."""
        self.input_edit.setPlaceholderText(_("Search in terminal..."))
        self.prev_btn.setToolTip(_("Previous Match (Shift+Enter)"))
        self.next_btn.setToolTip(_("Next Match (Enter)"))
        self.close_btn.setToolTip(_("Close Search (Esc)"))
        if self.count_lbl.text() and "/" not in self.count_lbl.text():
            self.count_lbl.setText(_("No results"))


class TerminalWidget(QWidget):
    """
    High-performance Canvas Terminal view supporting PTY streaming,
    VT100 parsing, selection, mouse copying, search and custom themes.
    """
    title_changed = Signal(str)
    process_exited = Signal(int)
    request_settings = Signal()

    def __init__(self, command: str = "", working_dir: str = "", parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self.setProperty("_vitre_cursor_name", "ibeam")

        # Core Components
        self.config = terminal_config
        self.buffer = TerminalBuffer(cols=80, rows=24, max_scrollback=self.config.scrollback_lines)
        self.parser = VtParser(self.buffer)
        self.pty = PtySession(command=command, working_dir=working_dir, parent=self)

        # Connect signals
        self.pty.data_ready.connect(self._on_pty_data)
        self.pty.process_finished.connect(self._on_pty_finished)
        self.buffer.on_title_changed = self._on_title_from_buffer
        self.buffer.on_bell = self._on_bell_triggered

        # Layout & Widgets
        self._init_ui()
        self._load_theme()
        self._update_font_metrics()

        # Selection state: (start_line, start_col), (end_line, end_col)
        self.selection_start: Optional[Tuple[int, int]] = None
        self.selection_end: Optional[Tuple[int, int]] = None
        self.is_selecting = False

        # Search state
        self.search_query = ""
        self.search_matches: List[Tuple[int, int, int]] = []  # (line_idx, start_col, end_col)
        self.current_match_idx = -1

        # Cursor blink timer
        self.cursor_state = True
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self._toggle_cursor)
        if self.config.cursor_blink:
            self.blink_timer.start(500)

        # Visual bell flash
        self.flash_alpha = 0
        self.flash_timer = QTimer(self)
        self.flash_timer.timeout.connect(self._fade_flash)

        # Defer PTY start until widget has valid geometry (fixes top-gap / welcome hidden in history)
        self._pty_started = False
        self._pending_start = True
        self.config.subscribe(self._on_config_changed)

    def _init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Search Bar
        self.search_bar = TerminalSearchBar(self)
        self.search_bar.hide()
        self.search_bar.find_next.connect(self._search_next)
        self.search_bar.find_prev.connect(self._search_prev)
        self.search_bar.closed.connect(self._on_search_closed)
        self.main_layout.addWidget(self.search_bar)

        # Content area + Scrollbar
        self.content_widget = QWidget(self)
        content_layout = QHBoxLayout(self.content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        content_layout.addStretch(1)

        self.scrollbar = QScrollBar(Qt.Orientation.Vertical, self)
        self.scrollbar.setStyleSheet("""
            QScrollBar:vertical {
                background: transparent;
                width: 8px;
                margin: 4px 2px 4px 0px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                min-height: 28px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(56, 189, 248, 0.55);
                border: 1px solid rgba(56, 189, 248, 0.80);
            }
            QScrollBar::handle:vertical:pressed {
                background: rgba(56, 189, 248, 0.85);
                border: 1px solid #38bdf8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: transparent;
                border: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)
        self.scrollbar.valueChanged.connect(self._on_scroll)
        content_layout.addWidget(self.scrollbar)

        self.main_layout.addWidget(self.content_widget, 1)

    def showEvent(self, event):
        super().showEvent(event)
        self._recalc_grid()
        # Start PTY after first valid geometry is known — ensures initial
        # banner / prompt is rendered at correct columns and not pushed
        # into scrollback history (which caused the empty top gap).
        if self._pending_start and not self._pty_started:
            # If widget is now visible and has sane grid, start PTY
            if self.buffer.cols >= 10 and self.buffer.rows >= 4 and self.width() >= 100:
                self.pty.start(self.buffer.cols, self.buffer.rows)
                self._pty_started = True
                self._pending_start = False
            else:
                # Fallback: try again shortly
                QTimer.singleShot(50, self._try_start_pty)

    def _try_start_pty(self):
        if self._pty_started or not self._pending_start:
            return
        if self.width() < 100 or self.height() < 60:
            QTimer.singleShot(50, self._try_start_pty)
            return
        self._recalc_grid()
        self.pty.start(self.buffer.cols, self.buffer.rows)
        self._pty_started = True
        self._pending_start = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._recalc_grid()

    def open_search(self):
        """Opens search bar and sets focus to search input."""
        self.search_bar.show_and_focus()
        self._recalc_grid()

    def _on_search_closed(self):
        self.search_bar.hide()
        self.search_matches.clear()
        self.search_query = ""
        self.current_match_idx = -1
        self._recalc_grid()
        self.setFocus()
        self.update()

    def _load_theme(self):
        """Loads active color theme."""
        theme_def = ThemeResolver.get_theme(self.config.theme_name, self.config.get("custom_theme"))
        self.theme_colors = ThemeResolver.get_palette_qcolors(theme_def)
        self.ansi_colors = ThemeResolver.get_ansi_colors(theme_def)
        self.parser.update_palette(self.ansi_colors)
        self.update()

    def _update_font_metrics(self):
        """Calculates fixed-width cell metrics for monospace fonts."""
        families = [f.strip() for f in self.config.font_family.split(",")]
        self.terminal_font = QFont(families[0], self.config.font_size)
        self.terminal_font.setStyleHint(QFont.StyleHint.Monospace)
        self.terminal_font.setFixedPitch(True)

        fm = QFontMetrics(self.terminal_font)
        self.char_width = max(1, fm.horizontalAdvance("M"))
        self.char_height = max(1, int(fm.height() * self.config.line_height))
        self.font_ascent = fm.ascent()

        # Bold and Italic fonts
        self.bold_font = QFont(self.terminal_font)
        self.bold_font.setBold(True)
        self.italic_font = QFont(self.terminal_font)
        self.italic_font.setItalic(True)
        self.bold_italic_font = QFont(self.terminal_font)
        self.bold_italic_font.setBold(True)
        self.bold_italic_font.setItalic(True)

        self._recalc_grid()

    def _recalc_grid(self):
        """Recalculates cols and rows from current widget dimensions."""
        # Guard against premature sizing during construction / offscreen init
        if self.width() <= 0 or self.height() <= 0:
            return
        if not hasattr(self, 'char_width') or self.char_width <= 1 or self.char_height <= 1:
            return
        # Defer calculation while widget is still at placeholder size (pre-show)
        if self.width() < 100 or self.height() < 60:
            return
        padding_x = 8
        padding_y = 6
        search_h = (self.search_bar.height() if self.search_bar.isVisible() else 0)
        available_w = max(100, self.width() - padding_x - self.scrollbar.width() - 4)
        available_h = max(60, self.height() - padding_y - search_h - 4)

        cols = max(10, available_w // self.char_width)
        rows = max(4, available_h // self.char_height)

        self.buffer.resize(cols, rows)
        # Spurious empty history created during initial placeholder sizing
        # would appear as scrollable blank gap at the top — remove it
        if len(self.buffer.history) > 0:
            if all(not line.get_text().strip() for line in self.buffer.history):
                # Only clear if content is still essentially empty (no real output yet beyond banner)
                # Keep at least banner if present - check if screen also mostly empty
                # For fully empty history, it is artificial placeholder
                self.buffer.history.clear()
        self.pty.resize(cols, rows)
        self._update_scrollbar()
        self.update()

    def _update_scrollbar(self):
        """Updates scrollbar range and position."""
        total_lines = len(self.buffer.get_all_lines())
        visible_rows = self.buffer.rows
        max_val = max(0, total_lines - visible_rows)
        self.scrollbar.setMaximum(max_val)
        if not self.scrollbar.isSliderDown():
            self.scrollbar.setValue(max_val)

    def _on_scroll(self, value: int):
        self.update()

    def _on_pty_data(self, data: bytes):
        """Processes incoming data from PTY process."""
        self.parser.feed_bytes(data)
        if not getattr(self, "search_bar", None) or not self.search_bar.isVisible():
            if self.search_matches:
                self.search_matches.clear()
        elif self.search_query:
            self._perform_search(self.search_query, False)
        self._update_scrollbar()
        self.update()

    def _on_pty_finished(self, exit_code: int):
        self.process_exited.emit(exit_code)

    def _on_title_from_buffer(self, title: str):
        if title:
            self.title_changed.emit(title)

    def _on_bell_triggered(self):
        mode = self.config.bell_mode
        if mode == "visual":
            self.flash_alpha = 120
            self.flash_timer.start(30)
        elif mode == "sound":
            QApplication.beep()

    def _fade_flash(self):
        self.flash_alpha = max(0, self.flash_alpha - 20)
        if self.flash_alpha == 0:
            self.flash_timer.stop()
        self.update()

    def _toggle_cursor(self):
        # Only blink when widget has focus and window is active
        if not self.hasFocus() or not self.window().isActiveWindow():
            self.cursor_state = False
            self.blink_timer.stop()
            return
        self.cursor_state = not self.cursor_state
        self.update()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.cursor_state = True
        if self.config.cursor_blink and self.window().isActiveWindow():
            self.blink_timer.start(500)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.blink_timer.stop()
        self.cursor_state = False
        self.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        # Handle window activation change propagated via parent
        if event.type() == QEvent.Type.ActivationChange:
            if self.hasFocus() and self.window().isActiveWindow() and self.config.cursor_blink:
                self.blink_timer.start(500)
                self.cursor_state = True
            else:
                self.blink_timer.stop()
                self.cursor_state = False
            self.update()

    def _on_config_changed(self, key: str, value):
        if key in ("font_family", "font_size", "line_height"):
            self._update_font_metrics()
        elif key in ("theme", "custom_theme"):
            self._load_theme()
        elif key == "cursor_blink":
            if value:
                self.blink_timer.start(500)
            else:
                self.blink_timer.stop()
                self.cursor_state = True
        elif key == "scrollback_lines":
            self.buffer.max_scrollback = int(value)
        self.update()

    # --------------------------------------------------------------------------- #
    # Drawing & Paint Event
    # --------------------------------------------------------------------------- #
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # 1. Fill Background with soft translucent tint (letting frosted blur shine through)
        bg_color = self.theme_colors["background"]
        opacity = self.config.opacity
        if opacity < 1.0 or self.config.blur_enabled:
            alpha = max(10, min(240, int(opacity * 135)))
            bg_color = QColor(bg_color.red(), bg_color.green(), bg_color.blue(), alpha)
            painter.fillRect(self.rect(), bg_color)
        else:
            painter.fillRect(self.rect(), bg_color)

        padding_x = 8
        padding_y = 6 + (self.search_bar.height() if self.search_bar.isVisible() else 0)

        all_lines = self.buffer.get_all_lines()
        total_lines = len(all_lines)
        scroll_offset = self.scrollbar.value()
        visible_rows = self.buffer.rows

        start_line_idx = scroll_offset
        end_line_idx = min(total_lines, start_line_idx + visible_rows)

        # 2. Render Text Cells
        cursor_drawn = False
        for screen_row, line_idx in enumerate(range(start_line_idx, end_line_idx)):
            if line_idx >= len(all_lines):
                break
            line = all_lines[line_idx]
            y = padding_y + screen_row * self.char_height

            for col_idx, cell in enumerate(line.cells):
                if col_idx >= self.buffer.cols:
                    break
                x = padding_x + col_idx * self.char_width

                is_selected = self._is_cell_selected(line_idx, col_idx)
                is_search_match = self._is_cell_search_match(line_idx, col_idx)

                # Determine effective colors
                fg = cell.fg if cell.fg else self.theme_colors["foreground"]
                bg = cell.bg if cell.bg else None

                if cell.invert:
                    fg, bg = (bg if bg else self.theme_colors["background"]), fg

                if is_selected:
                    bg = self.theme_colors["selection"]
                    fg = QColor(255, 255, 255)
                elif is_search_match:
                    bg = QColor(234, 179, 8, 180)  # Yellow search highlight
                    fg = QColor(15, 23, 42)

                # Draw Cell Background
                if bg:
                    painter.fillRect(QRect(x, y, self.char_width, self.char_height), bg)

                # Draw Cursor — only when widget/window has focus
                has_focus = self.hasFocus() and self.window().isActiveWindow()
                is_cursor_pos = (
                    line_idx == (total_lines - visible_rows + self.buffer.cursor_y)
                    and col_idx == self.buffer.cursor_x
                    and self.buffer.cursor_visible
                )
                if is_cursor_pos and self.cursor_state and has_focus:
                    self._draw_cursor(painter, x, y)
                    cursor_drawn = True

                # Draw Character
                if cell.char and cell.char != " ":
                    painter.setPen(fg)
                    
                    # Choose font variant
                    if cell.bold and cell.italic:
                        painter.setFont(self.bold_italic_font)
                    elif cell.bold:
                        painter.setFont(self.bold_font)
                    elif cell.italic:
                        painter.setFont(self.italic_font)
                    else:
                        painter.setFont(self.terminal_font)

                    if cell.dim:
                        painter.setOpacity(0.6)
                    else:
                        painter.setOpacity(1.0)

                    painter.drawText(x, y + self.font_ascent, cell.char)
                    painter.setOpacity(1.0)

                    # Underline / Strikethrough
                    if cell.underline:
                        painter.drawLine(x, y + self.font_ascent + 2, x + self.char_width, y + self.font_ascent + 2)
                    if cell.strikethrough:
                        painter.drawLine(x, y + self.char_height // 2, x + self.char_width, y + self.char_height // 2)

        # 3. Visual Bell Flash Overlay
        if self.flash_alpha > 0:
            flash_color = QColor(255, 255, 255, self.flash_alpha)
            painter.fillRect(self.rect(), flash_color)

    def _draw_cursor(self, painter: QPainter, x: int, y: int):
        """Renders the cursor with configured shape (block/beam/underline)."""
        cursor_color = self.theme_colors["cursor"]
        shape = self.config.cursor_shape

        if shape == "beam":
            painter.fillRect(QRect(x, y, 2, self.char_height), cursor_color)
        elif shape == "underline":
            painter.fillRect(QRect(x, y + self.char_height - 2, self.char_width, 2), cursor_color)
        else:  # block
            painter.fillRect(QRect(x, y, self.char_width, self.char_height), QColor(cursor_color.red(), cursor_color.green(), cursor_color.blue(), 180))

    # --------------------------------------------------------------------------- #
    # Selection & Search
    # --------------------------------------------------------------------------- #
    def _is_cell_selected(self, line_idx: int, col_idx: int) -> bool:
        if not self.selection_start or not self.selection_end:
            return False
        s_line, s_col = self.selection_start
        e_line, e_col = self.selection_end
        if (s_line, s_col) > (e_line, e_col):
            (s_line, s_col), (e_line, e_col) = (e_line, e_col), (s_line, s_col)

        if line_idx < s_line or line_idx > e_line:
            return False
        if line_idx == s_line and line_idx == e_line:
            return s_col <= col_idx <= e_col
        if line_idx == s_line:
            return col_idx >= s_col
        if line_idx == e_line:
            return col_idx <= e_col
        return True

    def _is_cell_search_match(self, line_idx: int, col_idx: int) -> bool:
        if not getattr(self, "search_bar", None) or not self.search_bar.isVisible() or not self.search_matches:
            return False
        for match_line, s_col, e_col in self.search_matches:
            if match_line == line_idx and s_col <= col_idx <= e_col:
                return True
        return False

    def copy_selection(self):
        """Copies currently selected text to clipboard."""
        if not self.selection_start or not self.selection_end:
            return
        s_line, s_col = self.selection_start
        e_line, e_col = self.selection_end
        if (s_line, s_col) > (e_line, e_col):
            (s_line, s_col), (e_line, e_col) = (e_line, e_col), (s_line, s_col)

        all_lines = self.buffer.get_all_lines()
        selected_text = []
        for l_idx in range(s_line, min(len(all_lines), e_line + 1)):
            line = all_lines[l_idx]
            line_str = "".join(c.char for c in line.cells)
            if l_idx == s_line and l_idx == e_line:
                selected_text.append(line_str[s_col:e_col + 1])
            elif l_idx == s_line:
                selected_text.append(line_str[s_col:])
            elif l_idx == e_line:
                selected_text.append(line_str[:e_col + 1])
            else:
                selected_text.append(line_str)

        text_to_copy = "\n".join(s.rstrip() for s in selected_text)
        if text_to_copy:
            QApplication.clipboard().setText(text_to_copy)

    def paste_clipboard(self):
        """Pastes clipboard text to the PTY session."""
        text = QApplication.clipboard().text()
        if text:
            self.pty.write(text.encode("utf-8"))

    def select_all(self):
        """Selects all lines in history and screen."""
        all_lines = self.buffer.get_all_lines()
        if all_lines:
            self.selection_start = (0, 0)
            self.selection_end = (len(all_lines) - 1, self.buffer.cols - 1)
            self.update()

    def clear_selection(self):
        self.selection_start = None
        self.selection_end = None
        self.update()

    def open_search(self):
        self.search_bar.show_and_focus()
        self._recalc_grid()

    def _search_next(self, query: str, match_case: bool):
        self._perform_search(query, match_case)
        if self.search_matches:
            self.current_match_idx = (self.current_match_idx + 1) % len(self.search_matches)
            self._scroll_to_match(self.search_matches[self.current_match_idx])
            self.search_bar.update_matches(self.current_match_idx + 1, len(self.search_matches))

    def _search_prev(self, query: str, match_case: bool):
        self._perform_search(query, match_case)
        if self.search_matches:
            self.current_match_idx = (self.current_match_idx - 1 + len(self.search_matches)) % len(self.search_matches)
            self._scroll_to_match(self.search_matches[self.current_match_idx])
            self.search_bar.update_matches(self.current_match_idx + 1, len(self.search_matches))

    def _perform_search(self, query: str, match_case: bool):
        self.search_query = query
        self.search_matches.clear()
        if not query or not getattr(self, "search_bar", None) or not self.search_bar.isVisible():
            self.update()
            return

        all_lines = self.buffer.get_all_lines()
        flags = 0 if match_case else re.IGNORECASE
        escaped_q = re.escape(query)

        for line_idx, line in enumerate(all_lines):
            line_text = "".join(c.char for c in line.cells)
            for m in re.finditer(escaped_q, line_text, flags):
                self.search_matches.append((line_idx, m.start(), m.end() - 1))

        self.update()

    def _scroll_to_match(self, match: Tuple[int, int, int]):
        line_idx, _, _ = match
        total_lines = len(self.buffer.get_all_lines())
        target_scroll = max(0, min(line_idx - 2, total_lines - self.buffer.rows))
        self.scrollbar.setValue(target_scroll)
        self.update()

    # --------------------------------------------------------------------------- #
    # User Input & Keyboard Handling
    # --------------------------------------------------------------------------- #
    def keyPressEvent(self, event: QKeyEvent):
        # Ignore input when terminal or window not focused
        if not self.hasFocus() or not self.window().isActiveWindow():
            event.ignore()
            return
        key = event.key()
        modifiers = event.modifiers()
        text = event.text()

        # Application Shortcuts
        if modifiers == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            if key == Qt.Key.Key_C:
                self.copy_selection()
                return
            elif key == Qt.Key.Key_V:
                self.paste_clipboard()
                return
            elif key == Qt.Key.Key_A:
                self.select_all()
                return
            elif key == Qt.Key.Key_F:
                self.open_search()
                return

        # Font Zoom Shortcuts
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
                self.config.set("font_size", min(36, self.config.font_size + 1))
                return
            elif key == Qt.Key.Key_Minus:
                self.config.set("font_size", max(8, self.config.font_size - 1))
                return
            elif key == Qt.Key.Key_0:
                self.config.set("font_size", 13)
                return

        # Escape closes search bar if open
        if key == Qt.Key.Key_Escape and self.search_bar.isVisible():
            self.search_bar.hide()
            self._recalc_grid()
            return

        # Terminal Key Mappings
        key_map = {
            Qt.Key.Key_Return: b"\r",
            Qt.Key.Key_Enter: b"\r",
            Qt.Key.Key_Backspace: b"\x7f",
            Qt.Key.Key_Tab: b"\t",
            Qt.Key.Key_Escape: b"\x1b",
            Qt.Key.Key_Up: b"\x1b[A",
            Qt.Key.Key_Down: b"\x1b[B",
            Qt.Key.Key_Right: b"\x1b[C",
            Qt.Key.Key_Left: b"\x1b[D",
            Qt.Key.Key_Home: b"\x1b[H",
            Qt.Key.Key_End: b"\x1b[F",
            Qt.Key.Key_PageUp: b"\x1b[5~",
            Qt.Key.Key_PageDown: b"\x1b[6~",
            Qt.Key.Key_Insert: b"\x1b[2~",
            Qt.Key.Key_Delete: b"\x1b[3~",
            Qt.Key.Key_F1: b"\x1bOP",
            Qt.Key.Key_F2: b"\x1bOQ",
            Qt.Key.Key_F3: b"\x1bOR",
            Qt.Key.Key_F4: b"\x1bOS",
            Qt.Key.Key_F5: b"\x1b[15~",
            Qt.Key.Key_F6: b"\x1b[17~",
            Qt.Key.Key_F7: b"\x1b[18~",
            Qt.Key.Key_F8: b"\x1b[19~",
            Qt.Key.Key_F9: b"\x1b[20~",
            Qt.Key.Key_F10: b"\x1b[21~",
            Qt.Key.Key_F11: b"\x1b[23~",
            Qt.Key.Key_F12: b"\x1b[24~",
        }

        # Ctrl+Key handling (e.g. Ctrl+C -> \x03)
        if modifiers & Qt.KeyboardModifier.ControlModifier and not (modifiers & Qt.KeyboardModifier.ShiftModifier):
            if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
                byte_val = key - Qt.Key.Key_A + 1
                self.pty.write(bytes([byte_val]))
                self.clear_selection()
                return

        if key in key_map:
            self.pty.write(key_map[key])
            self.clear_selection()
            return

        if text:
            self.pty.write(text.encode("utf-8"))
            self.clear_selection()

    # --------------------------------------------------------------------------- #
    # Mouse & Context Menu Handling
    # --------------------------------------------------------------------------- #
    def _pos_to_cell(self, pos: QPoint) -> Tuple[int, int]:
        """Converts mouse pixel coordinates to (buffer_line_idx, col_idx)."""
        padding_x = 8
        padding_y = 6 + (self.search_bar.height() if self.search_bar.isVisible() else 0)

        col = max(0, min(self.buffer.cols - 1, (pos.x() - padding_x) // self.char_width))
        screen_row = (pos.y() - padding_y) // self.char_height
        
        scroll_offset = self.scrollbar.value()
        line_idx = max(0, scroll_offset + screen_row)
        return (line_idx, col)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            # Check Ctrl+Click on URL
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                url = self._get_url_at_pos(event.pos())
                if url:
                    QDesktopServices.openUrl(QUrl(url))
                    return

            self.is_selecting = True
            cell = self._pos_to_cell(event.pos())
            # Clear previous selection; start new drag — no square highlight on single click
            self.selection_start = cell
            self.selection_end = None
            self.setFocus()
            self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        if self.property("_vitre_cursor_name") != "ibeam":
            self.setProperty("_vitre_cursor_name", "ibeam")
            self.setCursor(Qt.CursorShape.IBeamCursor)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.is_selecting:
            self.selection_end = self._pos_to_cell(event.pos())
            self.update()
        else:
            # Update cursor shape on URL hover
            url = self._get_url_at_pos(event.pos())
            if url:
                if self.property("_vitre_cursor_name") != "pointer":
                    self.setProperty("_vitre_cursor_name", "pointer")
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                    QToolTip.showText(event.globalPosition().toPoint(), f"Bağlantıyı Aç: {url} (Ctrl+Tık)")
            else:
                if self.property("_vitre_cursor_name") != "ibeam":
                    self.setProperty("_vitre_cursor_name", "ibeam")
                    self.setCursor(Qt.CursorShape.IBeamCursor)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_selecting = False
            # Single click without drag → clear square selection
            if self.selection_end is None or self.selection_start == self.selection_end:
                self.clear_selection()
                self.update()
                return
            if self.config.copy_on_select and self.selection_start != self.selection_end:
                self.copy_selection()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Selects word on double click."""
        if event.button() == Qt.MouseButton.LeftButton:
            line_idx, col_idx = self._pos_to_cell(event.pos())
            all_lines = self.buffer.get_all_lines()
            if line_idx < len(all_lines):
                line_str = "".join(c.char for c in all_lines[line_idx].cells)
                # Find word bounds
                start = col_idx
                while start > 0 and line_str[start - 1] not in " \t\n\r\"'()[]{}<>,;":
                    start -= 1
                end = col_idx
                while end < len(line_str) - 1 and line_str[end + 1] not in " \t\n\r\"'()[]{}<>,;":
                    end += 1
                self.selection_start = (line_idx, start)
                self.selection_end = (line_idx, end)
                self.update()

    def retranslate_ui(self):
        """Propagates retranslation to child search bar."""
        if hasattr(self, "search_bar") and self.search_bar:
            self.search_bar.retranslate_ui()

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        step = -3 if delta > 0 else 3
        self.scrollbar.setValue(self.scrollbar.value() + step)

    def contextMenuEvent(self, event):
        menu = VitreMenu(parent=self)

        has_selection = self.selection_start is not None and self.selection_start != self.selection_end
        copy_act = menu.addAction(_("Copy (Ctrl+Shift+C)"), self.copy_selection)
        copy_act.setIcon(IconHelper.icon("copy", "#38bdf8", 14))
        copy_act.setEnabled(has_selection)

        paste_act = menu.addAction(_("Paste (Ctrl+Shift+V)"), self.paste_clipboard)
        paste_act.setIcon(IconHelper.icon("paste", "#38bdf8", 14))
        paste_act.setEnabled(bool(QApplication.clipboard().text()))

        select_all_act = menu.addAction(_("Select All (Ctrl+Shift+A)"), self.select_all)
        select_all_act.setIcon(IconHelper.icon("layout", "#38bdf8", 14))

        menu.addSeparator()

        url = self._get_url_at_pos(event.pos())
        if url:
            url_act = menu.addAction(f"{_('Open Link')}: {url[:30]}...", lambda: QDesktopServices.openUrl(QUrl(url)))
            url_act.setIcon(IconHelper.icon("network", "#38bdf8", 14))
            menu.addSeparator()

        find_act = menu.addAction(_("Find... (Ctrl+Shift+F)"), self.open_search)
        find_act.setIcon(IconHelper.icon("search", "#38bdf8", 14))

        clear_act = menu.addAction(_("Clear Screen (Ctrl+L)"), lambda: self.pty.write(b"\x0c"))
        clear_act.setIcon(IconHelper.icon("refresh", "#38bdf8", 14))

        menu.addSeparator()
        settings_act = menu.addAction(_("Terminal Settings..."), lambda: self.request_settings.emit())
        settings_act.setIcon(IconHelper.icon("settings", "#38bdf8", 14))

        menu.exec(event.globalPos())

    def _get_url_at_pos(self, pos: QPoint) -> Optional[str]:
        """Detects if hover position sits on an active URL string."""
        line_idx, col_idx = self._pos_to_cell(pos)
        all_lines = self.buffer.get_all_lines()
        if line_idx < len(all_lines):
            line_str = "".join(c.char for c in all_lines[line_idx].cells)
            for match in URL_REGEX.finditer(line_str):
                if match.start() <= col_idx <= match.end():
                    return match.group(0)
        return None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._recalc_grid()

    def closeEvent(self, event):
        self.pty.terminate()
        super().closeEvent(event)
