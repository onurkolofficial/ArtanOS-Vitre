# -*- coding: utf-8 -*-
"""
Vitre Notepad - Acrylic Status Bar
Displays cursor coordinates, word/character metrics, encoding, and zoom percentage
with full VitreTheme reactivity.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame
from src.vitre_ui import VitreLayout, VitreLabel, VitreText, VitreButton
from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreTheme, VitrePalette, Colors
from src.vitre_notepad.core.text_utils import format_cursor_pos, format_counts_summary


class NotepadStatusBar(QFrame):
    """
    Bottom acrylic status bar for Vitre Notepad.
    """
    zoom_reset_requested = Signal()

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("notepadStatusBar")
        self.setFixedHeight(26)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        lay = VitreLayout.horizontal(parent=self, spacing=16, margins=(14, 0, 14, 0))

        # Left: Line & Column
        self.lbl_cursor = VitreText(format_cursor_pos(1, 1), size=11, color="#94a3b8", parent=self)
        lay.addWidget(self.lbl_cursor)

        # Words & Characters
        self.lbl_counts = VitreText(format_counts_summary(0, 0), size=11, color="#94a3b8", parent=self)
        lay.addWidget(self.lbl_counts)

        # Selection info
        self.lbl_selection = VitreText("", size=11, color="#94a3b8", parent=self)
        lay.addWidget(self.lbl_selection)

        lay.addStretch(1)

        # Right: File type / format
        self.lbl_format = VitreText(_("Plain Text"), size=11, color="#94a3b8", parent=self)
        lay.addWidget(self.lbl_format)

        # Encoding
        self.lbl_encoding = VitreText("UTF-8", size=11, color="#94a3b8", parent=self)
        lay.addWidget(self.lbl_encoding)

        # Zoom Button (clickable to reset)
        self.btn_zoom = VitreButton("100%", parent=self, variant="ghost")
        self.btn_zoom.setObjectName("btnZoom")
        self.btn_zoom.setToolTip(_("Click to reset zoom (Ctrl+0)"))
        self.btn_zoom.setCursor(Qt.PointingHandCursor)
        self.btn_zoom.clicked.connect(self.zoom_reset_requested.emit)
        lay.addWidget(self.btn_zoom)

    def apply_palette(self, palette: VitrePalette):
        self.is_dark = (palette.mode.value == "dark")
        bg = Colors.to_rgba(palette.bg_surface, 0.45)
        border = palette.border
        text_color = palette.text_muted
        accent = palette.accent
        hover_bg = Colors.to_rgba(palette.accent, 0.15)

        self.setStyleSheet(f"""
            QFrame#notepadStatusBar {{
                background: {bg};
                border-top: 1px solid {border};
            }}
            QLabel {{
                color: {text_color};
                font-size: 11px;
                background: transparent;
            }}
            QPushButton#btnZoom {{
                color: {text_color};
                font-size: 11px;
                font-weight: 500;
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 1px 6px;
            }}
            QPushButton#btnZoom:hover {{
                background: {hover_bg};
                color: {accent};
            }}
        """)
        self.lbl_selection.setStyleSheet(f"color: {accent}; font-size: 11px; background: transparent;")

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        self.apply_palette(VitreTheme.current())

    def update_cursor_info(self, line: int, col: int, words: int, chars: int, sel_chars: int = 0):
        self.lbl_cursor.setText(format_cursor_pos(line, col))
        self.lbl_counts.setText(format_counts_summary(words, chars))
        if sel_chars > 0:
            self.lbl_selection.setText(f"({sel_chars} {_('selected')})")
        else:
            self.lbl_selection.setText("")

    def update_cursor_pos(self, line: int, col: int):
        self.lbl_cursor.setText(format_cursor_pos(line, col))

    def update_counts(self, words: int, chars: int, sel_chars: int = 0):
        self.lbl_counts.setText(format_counts_summary(words, chars, sel_chars))

    def set_format(self, format_name: str):
        self.lbl_format.setText(format_name)

    set_file_format = set_format

    def set_encoding(self, encoding: str):
        self.lbl_encoding.setText(encoding)

    def update_zoom(self, percent: int):
        self.btn_zoom.setText(f"{percent}%")

    set_zoom = update_zoom
