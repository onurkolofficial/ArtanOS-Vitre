# -*- coding: utf-8 -*-
"""
Vitre Notepad - Menu & Formatting Toolbar Components
Features:
  - Upper Row: "Dosya | Görünüm | Düzen" dropdown menu buttons + Font & Size pickers
    (Powered by VitreMenu with full icon and elision support)
  - Lower Row: Pixel-perfect formatting toolstrip:
    [Font Dialog] | [B] [I] [U] [S] [A] [Highlighter] [Tx] |
    [Align Left] [Center] [Right] [Justify] [Bullet] [Number] | [Word Wrap] [Markdown M↓]
  - Integrated with acrylic VitreColorDialog and VitreFontDialog.
"""

from typing import List, Optional
from PySide6.QtCore import Qt, QSize, Signal, QPoint
from PySide6.QtWidgets import (
    QFrame, QPushButton, QToolButton,
    QComboBox, QFontComboBox, QWidget
)
from src.vitre_ui import VitreLayout, VitreButton
from PySide6.QtGui import QFont, QColor, QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_ui.dialogs.dialog import VitreColorDialog
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui import VitreTheme


class NotepadToolbar(QFrame):
    """
    Two-tier toolbar for Vitre Notepad:
    Row 1: Menu buttons (Dosya | Görünüm | Düzen) and font typography family/size.
    Row 2: Formatting toolstrip matching the user interface specifications.
    """
    # File signals
    new_clicked = Signal()
    open_clicked = Signal()
    save_clicked = Signal()
    save_as_clicked = Signal()
    export_clicked = Signal(str)  # 'html', 'pdf', 'txt', 'md'
    close_tab_clicked = Signal()
    quit_clicked = Signal()

    # Edit signals
    undo_clicked = Signal()
    redo_clicked = Signal()
    cut_clicked = Signal()
    copy_clicked = Signal()
    paste_clicked = Signal()
    select_all_clicked = Signal()
    find_clicked = Signal()
    settings_clicked = Signal()

    # View signals
    wrap_toggled = Signal(bool)
    markdown_preview_toggled = Signal(bool)
    zoom_in_clicked = Signal()
    zoom_out_clicked = Signal()
    zoom_reset_clicked = Signal()
    toggle_fullscreen_clicked = Signal()

    # Formatting signals
    bold_toggled = Signal(bool)
    italic_toggled = Signal(bool)
    underline_toggled = Signal(bool)
    strike_toggled = Signal(bool)
    font_family_changed = Signal(str)
    font_size_changed = Signal(int)
    text_color_changed = Signal(QColor)
    highlight_color_changed = Signal(QColor)
    clear_format_clicked = Signal()

    # Alignment signals
    align_changed = Signal(Qt.AlignmentFlag)

    # Lists
    bullet_list_clicked = Signal()
    number_list_clicked = Signal()

    COMMON_FONT_SIZES = [8, 9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("notepadToolbar")
        self.setFixedHeight(72)
        self.setMinimumWidth(520)
        self.setProperty("no_drag_scroll", True)
        setattr(self, "no_drag_scroll", True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._format_buttons = []
        self._init_ui()
        self.apply_theme(is_dark)
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette):
        is_dark = getattr(palette, "is_dark", True)
        if callable(is_dark):
            is_dark = is_dark()
        self.apply_theme(bool(is_dark))

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_lay = VitreLayout.vertical(parent=self, spacing=2, margins=(8, 2, 8, 4))

        # =====================================================================
        # ROW 1: MENU BUTTONS ("Dosya | Görünüm | Düzen") & FONT CONTROLS
        # =====================================================================
        self.menu_row = QWidget(self)
        self.menu_row.setObjectName("notepadMenuRow")
        self.menu_row.setFixedHeight(30)
        self.menu_row.setProperty("no_drag_scroll", True)
        setattr(self.menu_row, "no_drag_scroll", True)
        self.menu_row.setStyleSheet("QWidget#notepadMenuRow { background: transparent; }")
        menu_lay = VitreLayout.horizontal(parent=self.menu_row, spacing=2, margins=0)

        # 1.1 "Dosya" (File) Menu Button
        self.btn_menu_file = VitreButton(_("File"), parent=self.menu_row, variant="ghost")
        self.btn_menu_file.setObjectName("menuBtn")
        self.btn_menu_file.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self._setup_file_menu()
        menu_lay.addWidget(self.btn_menu_file)

        # 1.2 "Görünüm" (View) Menu Button
        self.btn_menu_view = VitreButton(_("View"), parent=self.menu_row, variant="ghost")
        self.btn_menu_view.setObjectName("menuBtn")
        self.btn_menu_view.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self._setup_view_menu()
        menu_lay.addWidget(self.btn_menu_view)

        # 1.3 "Düzen" (Edit) Menu Button
        self.btn_menu_edit = VitreButton(_("Edit"), parent=self.menu_row, variant="ghost")
        self.btn_menu_edit.setObjectName("menuBtn")
        self.btn_menu_edit.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self._setup_edit_menu()
        menu_lay.addWidget(self.btn_menu_edit)

        # Backward compatibility references for tests and shortcuts
        self.btn_new = QPushButton(self)
        self.btn_new.setVisible(False)
        self.btn_new.clicked.connect(self.new_clicked.emit)

        self.btn_open = QPushButton(self)
        self.btn_open.setVisible(False)
        self.btn_open.clicked.connect(self.open_clicked.emit)

        self.btn_save = QPushButton(self)
        self.btn_save.setVisible(False)
        self.btn_save.clicked.connect(self.save_clicked.emit)

        self.btn_save_as = QPushButton(self)
        self.btn_save_as.setVisible(False)
        self.btn_save_as.clicked.connect(self.save_as_clicked.emit)

        self.btn_undo = QPushButton(self)
        self.btn_undo.setVisible(False)
        self.btn_undo.clicked.connect(self.undo_clicked.emit)

        self.btn_redo = QPushButton(self)
        self.btn_redo.setVisible(False)
        self.btn_redo.clicked.connect(self.redo_clicked.emit)

        self.btn_find = QPushButton(self)
        self.btn_find.setVisible(False)
        self.btn_find.clicked.connect(self.find_clicked.emit)

        menu_lay.addStretch(1)

        # Settings Trigger Button in menu row
        self.btn_settings = VitreButton(parent=self.menu_row, variant="ghost")
        self.btn_settings.setObjectName("btnToolbarSettings")
        self.btn_settings.setFixedSize(28, 24)
        self.btn_settings.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_settings.setToolTip(_("Ayarlar (Ctrl+,)"))
        self.btn_settings.clicked.connect(self.settings_clicked.emit)
        menu_lay.addWidget(self.btn_settings)

        # Typography Font Family & Size Comboboxes (retained hidden for backward-compatibility & testing)
        self.combo_font = QFontComboBox(self)
        self.combo_font.setVisible(False)
        self.combo_font.currentFontChanged.connect(self._on_font_family_changed)

        self.combo_size = QComboBox(self)
        self.combo_size.setVisible(False)
        self.combo_size.setEditable(True)
        for sz in self.COMMON_FONT_SIZES:
            self.combo_size.addItem(str(sz))
        self.combo_size.setCurrentText("12")
        self.combo_size.currentTextChanged.connect(self._on_font_size_changed)

        root_lay.addWidget(self.menu_row)

        # Separator line between rows (kept transparent to maintain clean frosted glass look)
        self.row_sep = QFrame(self)
        self.row_sep.setFixedHeight(0)
        self.row_sep.setStyleSheet("background: transparent;")
        self.row_sep.hide()
        root_lay.addWidget(self.row_sep)

        # =====================================================================
        # ROW 2: FORMATTING TOOLSTRIP
        # [Font Dialog] | [B] [I] [U] [S] [A] [Highlighter] [Tx] |
        # [Align Left] [Center] [Right] [Justify] [Bullet] [Number] | [Word Wrap] [Markdown M↓]
        # =====================================================================
        self.format_row = QWidget(self)
        self.format_row.setFixedHeight(32)
        self.format_row.setProperty("no_drag_scroll", True)
        setattr(self.format_row, "no_drag_scroll", True)
        self.format_row.setStyleSheet("background: transparent;")
        fmt_lay = VitreLayout.horizontal(parent=self.format_row, spacing=3, margins=(0, 2, 0, 0))

        # 0. Font & Typography Dialog trigger
        self.btn_font = self._create_format_btn("font", _("Font & Typography... (Ctrl+Shift+F)"), self._prompt_font_dialog)
        fmt_lay.addWidget(self.btn_font)
        fmt_lay.addWidget(self._create_separator())

        # 1. Bold (B)
        self.btn_bold = self._create_format_toggle_btn("bold", _("Bold (Ctrl+B)"), self.bold_toggled.emit)
        fmt_lay.addWidget(self.btn_bold)

        # 2. Italic (I)
        self.btn_italic = self._create_format_toggle_btn("italic", _("Italic (Ctrl+I)"), self.italic_toggled.emit)
        fmt_lay.addWidget(self.btn_italic)

        # 3. Underline (U)
        self.btn_underline = self._create_format_toggle_btn("underline", _("Underline (Ctrl+U)"), self.underline_toggled.emit)
        fmt_lay.addWidget(self.btn_underline)

        # 4. Strikethrough (S)
        self.btn_strike = self._create_format_toggle_btn("strikethrough", _("Strikethrough"), self.strike_toggled.emit)
        fmt_lay.addWidget(self.btn_strike)

        # 5. Text Color (A) - Uses acrylic VitreColorDialog
        self.btn_color = self._create_format_btn("text_color", _("Text Color"), self._prompt_text_color)
        fmt_lay.addWidget(self.btn_color)

        # 6. Highlighter / Pipette - Uses acrylic VitreColorDialog
        self.btn_highlight = self._create_format_btn("highlighter", _("Highlight Color"), self._prompt_highlight_color)
        fmt_lay.addWidget(self.btn_highlight)

        # 7. Clear Formatting (Tx)
        self.btn_clear_fmt = self._create_format_btn("clear_format", _("Clear Formatting"), self.clear_format_clicked.emit)
        fmt_lay.addWidget(self.btn_clear_fmt)

        # 8. Vertical Separator (|)
        fmt_lay.addWidget(self._create_separator())

        # 9. Align Left
        self.btn_align_left = self._create_format_btn("align_left", _("Align Left"), lambda: self.align_changed.emit(Qt.AlignLeft))
        fmt_lay.addWidget(self.btn_align_left)

        # 10. Align Center
        self.btn_align_center = self._create_format_btn("align_center", _("Align Center"), lambda: self.align_changed.emit(Qt.AlignCenter))
        fmt_lay.addWidget(self.btn_align_center)

        # 11. Align Right
        self.btn_align_right = self._create_format_btn("align_right", _("Align Right"), lambda: self.align_changed.emit(Qt.AlignRight))
        fmt_lay.addWidget(self.btn_align_right)

        # 12. Align Justify
        self.btn_align_justify = self._create_format_btn("align_justify", _("Justify"), lambda: self.align_changed.emit(Qt.AlignJustify))
        fmt_lay.addWidget(self.btn_align_justify)

        # 13. Bullet List
        self.btn_bullet = self._create_format_btn("list_bullet", _("Bullet List"), self.bullet_list_clicked.emit)
        fmt_lay.addWidget(self.btn_bullet)

        # 14. Numbered List
        self.btn_number = self._create_format_btn("list_number", _("Numbered List"), self.number_list_clicked.emit)
        fmt_lay.addWidget(self.btn_number)

        fmt_lay.addStretch(1)

        # 15. Word Wrap (Curved arrow)
        self.btn_wrap = self._create_format_toggle_btn("word_wrap", _("Toggle Word Wrap"), self.wrap_toggled.emit)
        self.btn_wrap.setChecked(True)
        fmt_lay.addWidget(self.btn_wrap)

        # 16. Markdown [M↓] Preview Switch
        self.btn_markdown = self._create_format_toggle_btn("markdown", _("Toggle Markdown Live Preview"), self.markdown_preview_toggled.emit)
        fmt_lay.addWidget(self.btn_markdown)

        root_lay.addWidget(self.format_row)

    # -------------------------------------------------------------------------
    # MENU DEFINITIONS
    # -------------------------------------------------------------------------
    def _setup_file_menu(self):
        self.file_menu = VitreMenu(self)
        act_new = self.file_menu.addAction(_("New Tab"), left_icon="file-plus")
        act_new.setShortcut("Ctrl+T")
        act_new.triggered.connect(self.new_clicked.emit)

        act_new_win = self.file_menu.addAction(_("New Document"), left_icon="file")
        act_new_win.setShortcut("Ctrl+N")
        act_new_win.triggered.connect(self.new_clicked.emit)

        act_open = self.file_menu.addAction(_("Open File..."), left_icon="folder-open")
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self.open_clicked.emit)

        self.file_menu.addSeparator()

        act_save = self.file_menu.addAction(_("Save"), left_icon="save")
        act_save.setShortcut("Ctrl+S")
        act_save.triggered.connect(self.save_clicked.emit)

        act_save_as = self.file_menu.addAction(_("Save As..."), left_icon="save")
        act_save_as.setShortcut("Ctrl+Shift+S")
        act_save_as.triggered.connect(self.save_as_clicked.emit)

        export_menu = self.file_menu.addMenu(_("Export Document"))
        exp_pdf = export_menu.addAction(_("Export as PDF (.pdf)"), left_icon="file-text")
        exp_pdf.triggered.connect(lambda: self.export_clicked.emit("pdf"))
        exp_html = export_menu.addAction(_("Export as HTML (.html)"), left_icon="code")
        exp_html.triggered.connect(lambda: self.export_clicked.emit("html"))
        exp_md = export_menu.addAction(_("Export as Markdown (.md)"), left_icon="markdown")
        exp_md.triggered.connect(lambda: self.export_clicked.emit("md"))
        exp_txt = export_menu.addAction(_("Export as Plain Text (.txt)"), left_icon="file")
        exp_txt.triggered.connect(lambda: self.export_clicked.emit("txt"))

        self.file_menu.addSeparator()

        act_close_tab = self.file_menu.addAction(_("Close Tab"), left_icon="x")
        act_close_tab.setShortcut("Ctrl+W")
        act_close_tab.triggered.connect(self.close_tab_clicked.emit)

        act_quit = self.file_menu.addAction(_("Quit"), left_icon="power")
        act_quit.setShortcut("Ctrl+Q")
        act_quit.triggered.connect(self.quit_clicked.emit)

        self.btn_menu_file.clicked.connect(lambda: self._show_popup_menu(self.file_menu, self.btn_menu_file))

    def _setup_view_menu(self):
        self.view_menu = VitreMenu(self)
        act_md = self.view_menu.addAction(_("Markdown Live Preview"), left_icon="markdown")
        act_md.setCheckable(True)
        act_md.setChecked(False)
        act_md.triggered.connect(lambda chk: self.btn_markdown.setChecked(chk))
        self.markdown_preview_toggled.connect(act_md.setChecked)

        act_wrap = self.view_menu.addAction(_("Word Wrap"), left_icon="word_wrap")
        act_wrap.setCheckable(True)
        act_wrap.setChecked(True)
        act_wrap.triggered.connect(lambda chk: self.btn_wrap.setChecked(chk))
        self.wrap_toggled.connect(act_wrap.setChecked)

        self.view_menu.addSeparator()

        act_zoom_in = self.view_menu.addAction(_("Zoom In"), left_icon="zoom-in")
        act_zoom_in.setShortcut("Ctrl++")
        act_zoom_in.triggered.connect(self.zoom_in_clicked.emit)

        act_zoom_out = self.view_menu.addAction(_("Zoom Out"), left_icon="zoom-out")
        act_zoom_out.setShortcut("Ctrl+-")
        act_zoom_out.triggered.connect(self.zoom_out_clicked.emit)

        act_zoom_reset = self.view_menu.addAction(_("Reset Zoom"), left_icon="refresh-cw")
        act_zoom_reset.setShortcut("Ctrl+0")
        act_zoom_reset.triggered.connect(self.zoom_reset_clicked.emit)

        self.view_menu.addSeparator()

        act_font = self.view_menu.addAction(_("Font & Typography..."), left_icon="font")
        act_font.setShortcut("Ctrl+Shift+F")
        act_font.triggered.connect(self._prompt_font_dialog)
        self.addAction(act_font)

        act_fs = self.view_menu.addAction(_("Toggle Fullscreen"), left_icon="maximize")
        act_fs.setShortcut("F11")
        act_fs.triggered.connect(self.toggle_fullscreen_clicked.emit)

        self.view_menu.addSeparator()
        act_settings = self.view_menu.addAction(_("Settings..."), left_icon="settings")
        act_settings.setShortcut("Ctrl+,")
        act_settings.triggered.connect(self.settings_clicked.emit)
        self.addAction(act_settings)

        self.btn_menu_view.clicked.connect(lambda: self._show_popup_menu(self.view_menu, self.btn_menu_view))

    def _setup_edit_menu(self):
        self.edit_menu = VitreMenu(self)
        act_undo = self.edit_menu.addAction(_("Undo"), left_icon="undo")
        act_undo.setShortcut("Ctrl+Z")
        act_undo.triggered.connect(self.undo_clicked.emit)

        act_redo = self.edit_menu.addAction(_("Redo"), left_icon="redo")
        act_redo.setShortcut("Ctrl+Y")
        act_redo.triggered.connect(self.redo_clicked.emit)

        self.edit_menu.addSeparator()

        act_cut = self.edit_menu.addAction(_("Cut"), left_icon="scissors")
        act_cut.setShortcut("Ctrl+X")
        act_cut.triggered.connect(self.cut_clicked.emit)

        act_copy = self.edit_menu.addAction(_("Copy"), left_icon="copy")
        act_copy.setShortcut("Ctrl+C")
        act_copy.triggered.connect(self.copy_clicked.emit)

        act_paste = self.edit_menu.addAction(_("Paste"), left_icon="clipboard")
        act_paste.setShortcut("Ctrl+V")
        act_paste.triggered.connect(self.paste_clicked.emit)

        act_sel = self.edit_menu.addAction(_("Select All"), left_icon="check-square")
        act_sel.setShortcut("Ctrl+A")
        act_sel.triggered.connect(self.select_all_clicked.emit)

        self.edit_menu.addSeparator()

        act_find = self.edit_menu.addAction(_("Find & Replace..."), left_icon="search")
        act_find.setShortcut("Ctrl+F")
        act_find.triggered.connect(self.find_clicked.emit)

        act_font_edit = self.edit_menu.addAction(_("Font & Typography..."), left_icon="font")
        act_font_edit.triggered.connect(self._prompt_font_dialog)

        self.btn_menu_edit.clicked.connect(lambda: self._show_popup_menu(self.edit_menu, self.btn_menu_edit))

    def _show_popup_menu(self, menu: VitreMenu, btn: QPushButton):
        pos = btn.mapToGlobal(QPoint(0, btn.height() + 2))
        menu.exec(pos)

    # -------------------------------------------------------------------------
    # FORMAT BUTTON FACTORY
    # -------------------------------------------------------------------------
    def _create_format_btn(self, icon_name: str, tooltip: str, callback) -> QToolButton:
        btn = QToolButton(self.format_row)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0" if self.is_dark else "#0f172a", 15))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tooltip)
        btn.setFixedSize(28, 28)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.clicked.connect(callback)
        self._format_buttons.append((btn, icon_name))
        return btn

    def _create_format_toggle_btn(self, icon_name: str, tooltip: str, callback) -> QToolButton:
        btn = QToolButton(self.format_row)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0" if self.is_dark else "#0f172a", 15))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tooltip)
        btn.setFixedSize(28, 28)
        btn.setCheckable(True)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.toggled.connect(callback)
        self._format_buttons.append((btn, icon_name))
        return btn

    def _create_separator(self) -> QWidget:
        sep = QWidget(self.format_row)
        sep.setFixedWidth(6)
        sep.setStyleSheet("background: transparent;")
        return sep

    # -------------------------------------------------------------------------
    # FONT & COLOR DIALOGS
    # -------------------------------------------------------------------------
    def _prompt_font_dialog(self):
        """Opens modern acrylic frosted-glass typography picker window."""
        from src.vitre_ui.dialogs.dialog import VitreFontDialog

        curr_family = self.combo_font.currentFont().family() if hasattr(self, "combo_font") else "Inter"
        try:
            curr_size = int(self.combo_size.currentText())
        except (ValueError, TypeError):
            curr_size = 12

        init_font = QFont(curr_family, curr_size)
        if hasattr(self, "btn_bold"):
            init_font.setBold(self.btn_bold.isChecked())
        if hasattr(self, "btn_italic"):
            init_font.setItalic(self.btn_italic.isChecked())

        font, ok = VitreFontDialog.getFont(
            initial=init_font,
            parent=self.window(),
            title=_("Font & Typography")
        )
        if ok and font:
            family = font.family()
            size = font.pointSize()

            self.set_font_family(family)
            self.set_font_size(size)
            self.font_family_changed.emit(family)
            self.font_size_changed.emit(size)

            if hasattr(self, "btn_bold") and font.bold() != self.btn_bold.isChecked():
                self.btn_bold.setChecked(font.bold())
                self.bold_toggled.emit(font.bold())

            if hasattr(self, "btn_italic") and font.italic() != self.btn_italic.isChecked():
                self.btn_italic.setChecked(font.italic())
                self.italic_toggled.emit(font.italic())

    def _prompt_text_color(self):
        col = VitreColorDialog.getColor(
            initial=self._current_text_color,
            parent=self.window(),
            title=_("Select Text Color")
        )
        if col.isValid():
            self._current_text_color = col
            self.text_color_changed.emit(col)

    def _prompt_highlight_color(self):
        col = VitreColorDialog.getColor(
            initial=self._current_highlight_color,
            parent=self.window(),
            title=_("Select Highlight Color")
        )
        if col.isValid():
            self._current_highlight_color = col
            self.highlight_color_changed.emit(col)

    # -------------------------------------------------------------------------
    # FONT CHANGED HANDLERS
    # -------------------------------------------------------------------------
    def _on_font_family_changed(self, font: QFont):
        if not self._block_signals:
            self.font_family_changed.emit(font.family())

    def _on_font_size_changed(self, text: str):
        if self._block_signals:
            return
        try:
            sz = int(text)
            if sz > 0:
                self.font_size_changed.emit(sz)
        except ValueError:
            pass

    # -------------------------------------------------------------------------
    # STATE SYNC WITH CURSOR
    # -------------------------------------------------------------------------
    def set_formatting_state(self, bold: bool, italic: bool, underline: bool, strike: bool):
        self._block_signals = True
        try:
            self.btn_bold.setChecked(bold)
            self.btn_italic.setChecked(italic)
            self.btn_underline.setChecked(underline)
            self.btn_strike.setChecked(strike)
        finally:
            self._block_signals = False

    def set_font_family(self, family: str):
        if not family:
            return
        self._block_signals = True
        try:
            self.combo_font.setCurrentFont(QFont(family))
        finally:
            self._block_signals = False

    def set_font_size(self, size: int):
        if size <= 0:
            return
        self._block_signals = True
        try:
            self.combo_size.setCurrentText(str(size))
        finally:
            self._block_signals = False

    def set_markdown_active(self, active: bool):
        self._block_signals = True
        try:
            self.btn_markdown.setChecked(active)
        finally:
            self._block_signals = False

    def sync_formatting(self, fmt, alignment: Qt.AlignmentFlag):
        self._block_signals = True
        try:
            self.btn_bold.setChecked(fmt.fontWeight() >= QFont.Bold)
            self.btn_italic.setChecked(fmt.fontItalic())
            self.btn_underline.setChecked(fmt.fontUnderline())
            self.btn_strike.setChecked(fmt.fontStrikeOut())

            fams = fmt.fontFamilies()
            fam = fams[0] if (isinstance(fams, (list, tuple)) and fams) else fmt.fontFamily()
            if fam:
                self.combo_font.setCurrentFont(QFont(fam))

            pt = int(fmt.fontPointSize())
            if pt > 0:
                self.combo_size.setCurrentText(str(pt))
        finally:
            self._block_signals = False

    # -------------------------------------------------------------------------
    # THEME STYLESHEET
    # -------------------------------------------------------------------------
    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            bg = "rgba(11, 15, 25, 0.40)"
            border = "rgba(0, 0, 0, 0.65)"
            menu_btn_hover = "rgba(255, 255, 255, 0.16)"
            menu_btn_hover_border = "rgba(255, 255, 255, 0.22)"
            menu_btn_hover_color = "#ffffff"
            menu_btn_pressed = "rgba(56, 189, 248, 0.25)"
            btn_hover = "rgba(255, 255, 255, 0.12)"
            btn_hover_border = "rgba(255, 255, 255, 0.18)"
            btn_checked_bg = "rgba(56, 189, 248, 0.25)"
            btn_checked_border = "1.5px solid #38bdf8"
            combo_bg = "rgba(255, 255, 255, 0.06)"
            combo_border = "rgba(255, 255, 255, 0.12)"
            text_color = "#f8fafc"
            icon_color = "#e2e8f0"
            sep_color = "rgba(255, 255, 255, 0.08)"
        else:
            bg = "rgba(248, 250, 252, 0.45)"
            border = "rgba(0, 0, 0, 0.15)"
            menu_btn_hover = "rgba(0, 0, 0, 0.08)"
            menu_btn_hover_border = "rgba(0, 0, 0, 0.16)"
            menu_btn_hover_color = "#000000"
            menu_btn_pressed = "rgba(2, 132, 199, 0.20)"
            btn_hover = "rgba(0, 0, 0, 0.08)"
            btn_hover_border = "rgba(0, 0, 0, 0.14)"
            btn_checked_bg = "rgba(2, 132, 199, 0.20)"
            btn_checked_border = "1.5px solid #0284c7"
            combo_bg = "rgba(0, 0, 0, 0.05)"
            combo_border = "rgba(0, 0, 0, 0.12)"
            text_color = "#0f172a"
            icon_color = "#1e293b"
            sep_color = "rgba(0, 0, 0, 0.08)"

        self.row_sep.setStyleSheet("background: transparent;")

        # Refresh all format toolbar button icons with new theme color
        for btn, icon_name in getattr(self, "_format_buttons", []):
            btn.setIcon(SvgIconHelper.icon(icon_name, icon_color, 15))

        if hasattr(self, "btn_settings") and self.btn_settings:
            self.btn_settings.setIcon(SvgIconHelper.icon("settings", icon_color, 14))

        # Refresh menus theme
        for m in (getattr(self, "file_menu", None), getattr(self, "view_menu", None), getattr(self, "edit_menu", None)):
            if m:
                m.theme = VitreTheme.current()

        self.setStyleSheet(f"""
            QFrame#notepadToolbar {{
                background: {bg};
                border-bottom: 1px solid {border};
            }}
            QPushButton#menuBtn {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 5px;
                color: {text_color};
                font-size: 12px;
                font-weight: 500;
                padding: 3px 9px;
            }}
            QPushButton#menuBtn:hover {{
                background: {menu_btn_hover};
                border: 1px solid {menu_btn_hover_border};
                color: {menu_btn_hover_color};
            }}
            QPushButton#menuBtn:pressed {{
                background: {menu_btn_pressed};
                border: 1px solid rgba(56, 189, 248, 0.40);
            }}
            QPushButton#btnToolbarSettings {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 5px;
                padding: 2px;
            }}
            QPushButton#btnToolbarSettings:hover {{
                background: {menu_btn_hover};
                border: 1px solid {menu_btn_hover_border};
            }}
            QPushButton#btnToolbarSettings:pressed {{
                background: {menu_btn_pressed};
                border: 1px solid rgba(56, 189, 248, 0.40);
            }}
            QToolButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 0px;
            }}
            QToolButton:hover {{
                background: {btn_hover};
                border: 1px solid {btn_hover_border};
            }}
            QToolButton:checked {{
                background: {btn_checked_bg};
                border: {btn_checked_border};
            }}
            QToolButton:pressed {{
                background: rgba(56, 189, 248, 0.35);
                border: 1.5px solid #38bdf8;
            }}
            QFontComboBox, QComboBox {{
                background: {combo_bg};
                border: 1px solid {combo_border};
                border-radius: 5px;
                color: {text_color};
                font-size: 11px;
                padding: 1px 6px;
            }}
            QFontComboBox:hover, QComboBox:hover {{
                border: 1px solid rgba(56, 189, 248, 0.40);
            }}
            QFontComboBox:focus, QComboBox:focus {{
                border: 1px solid #38bdf8;
            }}
            QComboBox::drop-down, QFontComboBox::drop-down {{
                border: none;
                width: 14px;
            }}
        """)
