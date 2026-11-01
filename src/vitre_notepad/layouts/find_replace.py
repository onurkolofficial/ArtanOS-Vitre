# -*- coding: utf-8 -*-
"""
Vitre Notepad - Find & Replace Floating / Embedded Bar
Modern, compact acrylic bar for text search and replace operations
with full VitreTheme reactivity.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QWidget
)
from src.vitre_ui import (
    VitreLayout, VitreLabel, VitreText, VitreInput, VitreButton, VitreCheckbox
)
from src.vitre_shell.core.i18n import _
from src.vitre_ui import SvgIconHelper, VitreTheme, VitrePalette, Colors


class FindReplaceBar(QFrame):
    """
    Compact acrylic search and replace toolbar that sits at the top of the editor.
    """
    find_next = Signal(str, bool, bool)        # (query, match_case, whole_words)
    find_prev = Signal(str, bool, bool)        # (query, match_case, whole_words)
    replace_one = Signal(str, str, bool, bool) # (query, replacement, match_case, whole_words)
    replace_all = Signal(str, str, bool, bool) # (query, replacement, match_case, whole_words)
    closed = Signal()

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("findReplaceBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        main_lay = VitreLayout.vertical(parent=self, spacing=4, margins=(10, 6, 10, 6))

        # Row 1: Find Row
        r1 = VitreLayout.horizontal(spacing=6, margins=0)

        icon_lbl = VitreLabel(parent=self)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("search", "#94a3b8", 14))
        r1.addWidget(icon_lbl)

        self.edit_find = VitreInput(parent=self)
        self.edit_find.setPlaceholderText(_("Find in text..."))
        self.edit_find.setFixedHeight(26)
        self.edit_find.textChanged.connect(self._on_find_text_changed)
        self.edit_find.returnPressed.connect(self._on_return_pressed)
        r1.addWidget(self.edit_find, 1)

        self.lbl_matches = VitreText("", size=11, color="#94a3b8", parent=self)
        r1.addWidget(self.lbl_matches)

        # Prev / Next buttons
        self.btn_prev = VitreButton(parent=self, variant="ghost")
        self.btn_prev.setIcon(SvgIconHelper.icon("arrow_up", "#e2e8f0", 12))
        self.btn_prev.setToolTip(_("Previous Match (Shift+Enter)"))
        self.btn_prev.setFixedSize(26, 26)
        self.btn_prev.setCursor(Qt.PointingHandCursor)
        self.btn_prev.clicked.connect(self._do_find_prev)
        r1.addWidget(self.btn_prev)

        self.btn_next = VitreButton(parent=self, variant="ghost")
        self.btn_next.setIcon(SvgIconHelper.icon("arrow_down", "#e2e8f0", 12))
        self.btn_next.setToolTip(_("Next Match (Enter)"))
        self.btn_next.setFixedSize(26, 26)
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.clicked.connect(self._do_find_next)
        r1.addWidget(self.btn_next)

        # Toggles
        self.chk_case = VitreCheckbox(_("Match Case"), self)
        self.chk_case.stateChanged.connect(self._on_find_text_changed)
        r1.addWidget(self.chk_case)

        self.chk_words = VitreCheckbox(_("Whole Words"), self)
        self.chk_words.stateChanged.connect(self._on_find_text_changed)
        r1.addWidget(self.chk_words)

        # Close
        self.btn_close = VitreButton(parent=self, variant="ghost")
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 10))
        self.btn_close.setToolTip(_("Close (Esc)"))
        self.btn_close.setFixedSize(22, 22)
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.clicked.connect(self.hide_bar)
        r1.addWidget(self.btn_close)

        main_lay.addLayout(r1)

        # Row 2: Replace Row
        self.replace_widget = QWidget(self)
        r2 = VitreLayout.horizontal(parent=self.replace_widget, spacing=6, margins=0)

        icon_rep = VitreLabel(parent=self.replace_widget)
        icon_rep.setPixmap(SvgIconHelper.pixmap("edit", "#94a3b8", 14))
        r2.addWidget(icon_rep)

        self.edit_replace = VitreInput(parent=self.replace_widget)
        self.edit_replace.setPlaceholderText(_("Replace with..."))
        self.edit_replace.setFixedHeight(26)
        self.edit_replace.returnPressed.connect(self._do_replace_one)
        r2.addWidget(self.edit_replace, 1)

        self.btn_replace = VitreButton(_("Replace"), parent=self.replace_widget, variant="secondary")
        self.btn_replace.setFixedHeight(26)
        self.btn_replace.setCursor(Qt.PointingHandCursor)
        self.btn_replace.clicked.connect(self._do_replace_one)
        r2.addWidget(self.btn_replace)

        self.btn_replace_all = VitreButton(_("Replace All"), parent=self.replace_widget, variant="secondary")
        self.btn_replace_all.setFixedHeight(26)
        self.btn_replace_all.setCursor(Qt.PointingHandCursor)
        self.btn_replace_all.clicked.connect(self._do_replace_all)
        r2.addWidget(self.btn_replace_all)

        main_lay.addWidget(self.replace_widget)

    def apply_palette(self, palette: VitrePalette):
        self.is_dark = (palette.mode.value == "dark")
        bg = Colors.to_rgba(palette.bg_surface, 0.70)
        border = palette.border
        text_color = palette.text_primary
        muted_color = palette.text_muted
        accent = palette.accent
        input_bg = Colors.to_rgba(palette.bg_card, 0.60)
        btn_bg = Colors.to_rgba(palette.accent, 0.20)
        btn_hover = Colors.to_rgba(palette.accent, 0.35)
        icon_col = "#e2e8f0" if self.is_dark else "#0f172a"
        close_col = "#94a3b8" if self.is_dark else "#64748b"
        if hasattr(self, "btn_prev") and self.btn_prev:
            self.btn_prev.setIcon(SvgIconHelper.icon("arrow_up", icon_col, 12))
        if hasattr(self, "btn_next") and self.btn_next:
            self.btn_next.setIcon(SvgIconHelper.icon("arrow_down", icon_col, 12))
        if hasattr(self, "btn_close") and self.btn_close:
            self.btn_close.setIcon(SvgIconHelper.icon("window_close", close_col, 10))

        self.setStyleSheet(f"""
            QFrame#findReplaceBar {{
                background: {bg};
                border-bottom: 1px solid {border};
            }}
            QLineEdit {{
                background: {input_bg};
                color: {text_color};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 2px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {accent};
            }}
            QToolButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
            }}
            QToolButton:hover {{
                background: {btn_bg};
                border: 1px solid {border};
            }}
            QPushButton {{
                background: {btn_bg};
                color: {text_color};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {btn_hover};
                border: 1px solid {accent};
            }}
            QCheckBox {{
                color: {muted_color};
                font-size: 11px;
                spacing: 4px;
            }}
            QCheckBox:hover {{
                color: {text_color};
            }}
        """)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        self.apply_palette(VitreTheme.current())

    def show_find(self):
        self.replace_widget.setVisible(False)
        self.setVisible(True)
        self.edit_find.setFocus()
        self.edit_find.selectAll()

    def show_replace(self):
        self.replace_widget.setVisible(True)
        self.setVisible(True)
        self.edit_find.setFocus()
        self.edit_find.selectAll()

    def hide_bar(self):
        self.setVisible(False)
        self.closed.emit()

    def set_match_count(self, count: int, current_idx: int = -1):
        if not self.edit_find.text():
            self.lbl_matches.setText("")
        elif count == 0:
            self.lbl_matches.setText(_("No results"))
            self.lbl_matches.setStyleSheet("color: #ef4444; font-size: 11px;")
        elif current_idx >= 0:
            self.lbl_matches.setText(f"{current_idx + 1} / {count}")
            self.lbl_matches.setStyleSheet("color: #38bdf8; font-size: 11px;")
        else:
            self.lbl_matches.setText(f"{count} {_('matches')}")
            self.lbl_matches.setStyleSheet("color: #94a3b8; font-size: 11px;")

    def _on_find_text_changed(self):
        query = self.edit_find.text()
        self.find_next.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _on_return_pressed(self):
        self._do_find_next()

    def _do_find_next(self):
        query = self.edit_find.text()
        self.find_next.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_find_prev(self):
        query = self.edit_find.text()
        self.find_prev.emit(query, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_replace_one(self):
        query = self.edit_find.text()
        replacement = self.edit_replace.text()
        self.replace_one.emit(query, replacement, self.chk_case.isChecked(), self.chk_words.isChecked())

    def _do_replace_all(self):
        query = self.edit_find.text()
        replacement = self.edit_replace.text()
        self.replace_all.emit(query, replacement, self.chk_case.isChecked(), self.chk_words.isChecked())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide_bar()
            event.accept()
        else:
            super().keyPressEvent(event)
