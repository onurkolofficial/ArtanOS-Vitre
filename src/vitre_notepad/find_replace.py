# -*- coding: utf-8 -*-
"""
Vitre Notepad - Find & Replace Floating / Embedded Bar
Modern, compact acrylic bar for text search and replace operations.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLineEdit, QPushButton,
    QLabel, QCheckBox, QToolButton, QWidget
)
from PySide6.QtGui import QKeySequence, QShortcut

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class FindReplaceBar(QFrame):
    """
    Compact acrylic search and replace toolbar that slides in or sits
    at the top of the editor.
    """
    find_next = Signal(str, bool, bool)       # (query, match_case, whole_words)
    find_prev = Signal(str, bool, bool)       # (query, match_case, whole_words)
    replace_one = Signal(str, str, bool, bool) # (query, replacement, match_case, whole_words)
    replace_all = Signal(str, str, bool, bool) # (query, replacement, match_case, whole_words)
    closed = Signal()

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("findReplaceBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.apply_theme(is_dark)

    def _init_ui(self):
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(10, 6, 10, 6)
        main_lay.setSpacing(4)

        # Row 1: Find Row
        r1 = QHBoxLayout()
        r1.setContentsMargins(0, 0, 0, 0)
        r1.setSpacing(6)

        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("search", "#94a3b8", 14))
        r1.addWidget(icon_lbl)

        self.edit_find = QLineEdit(self)
        self.edit_find.setPlaceholderText(_("Find in text..."))
        self.edit_find.setFixedHeight(26)
        self.edit_find.textChanged.connect(self._on_find_text_changed)
        self.edit_find.returnPressed.connect(self._on_return_pressed)
        r1.addWidget(self.edit_find, 1)

        self.lbl_matches = QLabel("", self)
        self.lbl_matches.setStyleSheet("color: #94a3b8; font-size: 11px;")
        r1.addWidget(self.lbl_matches)

        # Prev / Next buttons
        self.btn_prev = QToolButton(self)
        self.btn_prev.setIcon(SvgIconHelper.icon("arrow_up", "#e2e8f0", 12))
        self.btn_prev.setToolTip(_("Previous Match (Shift+Enter)"))
        self.btn_prev.setFixedSize(26, 26)
        self.btn_prev.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_prev.clicked.connect(self._do_find_prev)
        r1.addWidget(self.btn_prev)

        self.btn_next = QToolButton(self)
        self.btn_next.setIcon(SvgIconHelper.icon("arrow_down", "#e2e8f0", 12))
        self.btn_next.setToolTip(_("Next Match (Enter)"))
        self.btn_next.setFixedSize(26, 26)
        self.btn_next.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_next.clicked.connect(self._do_find_next)
        r1.addWidget(self.btn_next)

        # Toggles
        self.chk_case = QCheckBox(_("Match Case"), self)
        self.chk_case.stateChanged.connect(self._on_find_text_changed)
        r1.addWidget(self.chk_case)

        self.chk_words = QCheckBox(_("Whole Words"), self)
        self.chk_words.stateChanged.connect(self._on_find_text_changed)
        r1.addWidget(self.chk_words)

        self.btn_toggle_replace = QToolButton(self)
        self.btn_toggle_replace.setIcon(SvgIconHelper.icon("chevron_down", "#94a3b8", 12))
        self.btn_toggle_replace.setToolTip(_("Toggle Replace Mode"))
        self.btn_toggle_replace.setFixedSize(26, 26)
        self.btn_toggle_replace.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_toggle_replace.setCheckable(True)
        self.btn_toggle_replace.toggled.connect(self._toggle_replace_row)
        r1.addWidget(self.btn_toggle_replace)

        self.btn_close = QToolButton(self)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 11))
        self.btn_close.setToolTip(_("Close (Esc)"))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.hide_bar)
        r1.addWidget(self.btn_close)

        main_lay.addLayout(r1)

        # Row 2: Replace Row (hidden by default)
        self.replace_container = QWidget(self)
        r2 = QHBoxLayout(self.replace_container)
        r2.setContentsMargins(0, 0, 0, 0)
        r2.setSpacing(6)

        r_icon = QLabel(self.replace_container)
        r_icon.setPixmap(SvgIconHelper.pixmap("redo", "#94a3b8", 13))
        r2.addWidget(r_icon)

        self.edit_replace = QLineEdit(self.replace_container)
        self.edit_replace.setPlaceholderText(_("Replace with..."))
        self.edit_replace.setFixedHeight(26)
        self.edit_replace.returnPressed.connect(self._do_replace_one)
        r2.addWidget(self.edit_replace, 1)

        self.btn_replace = QPushButton(_("Replace"), self.replace_container)
        self.btn_replace.setFixedHeight(24)
        self.btn_replace.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_replace.clicked.connect(self._do_replace_one)
        r2.addWidget(self.btn_replace)

        self.btn_replace_all = QPushButton(_("Replace All"), self.replace_container)
        self.btn_replace_all.setFixedHeight(24)
        self.btn_replace_all.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_replace_all.clicked.connect(self._do_replace_all)
        r2.addWidget(self.btn_replace_all)

        main_lay.addWidget(self.replace_container)
        self.replace_container.setVisible(False)

        # Keyboard shortcut for Esc
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.hide_bar)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            bg = "rgba(15, 23, 42, 0.65)"
            border = "rgba(56, 189, 248, 0.30)"
            input_bg = "rgba(255, 255, 255, 0.08)"
            input_border = "rgba(255, 255, 255, 0.14)"
            input_focus = "#38bdf8"
            text_color = "#f8fafc"
            btn_bg = "rgba(255, 255, 255, 0.10)"
            btn_hover = "rgba(56, 189, 248, 0.25)"
        else:
            bg = "rgba(248, 250, 252, 0.70)"
            border = "rgba(0, 0, 0, 0.10)"
            input_bg = "rgba(255, 255, 255, 0.80)"
            input_border = "rgba(0, 0, 0, 0.15)"
            input_focus = "#0284c7"
            text_color = "#0f172a"
            btn_bg = "rgba(0, 0, 0, 0.05)"
            btn_hover = "rgba(0, 0, 0, 0.10)"

        self.setStyleSheet(f"""
            QFrame#findReplaceBar {{
                background: {bg};
                border-bottom: 1px solid {border};
            }}
            QLineEdit {{
                background: {input_bg};
                border: 1px solid {input_border};
                border-radius: 4px;
                color: {text_color};
                padding: 2px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {input_focus};
            }}
            QToolButton, QPushButton {{
                background: {btn_bg};
                border: 1px solid {border};
                border-radius: 4px;
                color: {text_color};
                font-size: 11px;
                padding: 2px 6px;
            }}
            QToolButton:hover, QPushButton:hover {{
                background: {btn_hover};
            }}
            QCheckBox {{
                color: {text_color};
                font-size: 11px;
            }}
        """)

    def _toggle_replace_row(self, checked: bool):
        self.replace_container.setVisible(checked)
        icon_name = "chevron_up" if checked else "chevron_down"
        self.btn_toggle_replace.setIcon(SvgIconHelper.icon(icon_name, "#94a3b8", 12))

    def show_find(self, initial_text: str = ""):
        self.setVisible(True)
        if initial_text:
            self.edit_find.setText(initial_text)
        self.edit_find.selectAll()
        self.edit_find.setFocus()
        self._on_find_text_changed()

    def show_replace(self, initial_text: str = ""):
        self.setVisible(True)
        self.btn_toggle_replace.setChecked(True)
        if initial_text:
            self.edit_find.setText(initial_text)
        self.edit_find.selectAll()
        self.edit_find.setFocus()
        self._on_find_text_changed()

    def hide_bar(self):
        self.setVisible(False)
        self.closed.emit()

    def set_match_status(self, current: int, total: int):
        if total == 0:
            self.lbl_matches.setText(_("No matches") if self.edit_find.text() else "")
        else:
            self.lbl_matches.setText(f"{current} / {total}")

    def _on_find_text_changed(self):
        query = self.edit_find.text()
        if query:
            self.find_next.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())
        else:
            self.lbl_matches.setText("")

    def _on_return_pressed(self):
        self._do_find_next()

    def _do_find_next(self):
        query = self.edit_find.text()
        if query:
            self.find_next.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_find_prev(self):
        query = self.edit_find.text()
        if query:
            self.find_prev.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_replace_one(self):
        query = self.edit_find.text()
        replacement = self.edit_replace.text()
        if query:
            self.replace_one.emit(query, replacement, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_replace_all(self):
        query = self.edit_find.text()
        replacement = self.edit_replace.text()
        if query:
            self.replace_all.emit(query, replacement, self.chk_case.isChecked(), self.chk_words.isChecked())
