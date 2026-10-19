# -*- coding: utf-8 -*-
"""
Vitre Notepad - Acrylic Status Bar
Displays line/column numbers, word/character count, encoding, and zoom percentage.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton
from src.vitre_shell.core.i18n import _
from src.vitre_shell.services.cursor_service import cursor_service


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
        self.apply_theme(is_dark)

    def _init_ui(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(16)

        # Left: Line & Column
        self.lbl_cursor = QLabel(_("Ln 1, Col 1"), self)
        lay.addWidget(self.lbl_cursor)

        # Words & Characters
        self.lbl_counts = QLabel(_("0 words, 0 characters"), self)
        lay.addWidget(self.lbl_counts)

        # Selection info
        self.lbl_selection = QLabel("", self)
        self.lbl_selection.setStyleSheet("color: #38bdf8;")
        lay.addWidget(self.lbl_selection)

        lay.addStretch(1)

        # Right: File type
        self.lbl_format = QLabel(_("Plain Text"), self)
        lay.addWidget(self.lbl_format)

        # Encoding
        self.lbl_encoding = QLabel("UTF-8", self)
        lay.addWidget(self.lbl_encoding)

        # Zoom Button (clickable to reset)
        self.btn_zoom = QPushButton("100%", self)
        self.btn_zoom.setObjectName("btnZoom")
        self.btn_zoom.setToolTip(_("Click to reset zoom (Ctrl+0)"))
        self.btn_zoom.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_zoom.clicked.connect(self.zoom_reset_requested.emit)
        lay.addWidget(self.btn_zoom)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            bg = "rgba(11, 15, 25, 0.40)"
            border = "rgba(255, 255, 255, 0.08)"
            text_color = "#94a3b8"
            hover_bg = "rgba(255, 255, 255, 0.10)"
        else:
            bg = "rgba(244, 245, 248, 0.45)"
            border = "rgba(0, 0, 0, 0.08)"
            text_color = "#64748b"
            hover_bg = "rgba(0, 0, 0, 0.06)"

        self.setStyleSheet(f"""
            QFrame#notepadStatusBar {{
                background: {bg};
                border-top: 1px solid {border};
            }}
            QLabel {{
                color: {text_color};
                font-size: 11px;
                font-family: 'Inter', 'Segoe UI', sans-serif;
            }}
            QPushButton#btnZoom {{
                background: transparent;
                border: none;
                border-radius: 3px;
                color: {text_color};
                font-size: 11px;
                padding: 1px 6px;
            }}
            QPushButton#btnZoom:hover {{
                background: {hover_bg};
                color: #38bdf8;
            }}
        """)

    def update_cursor_pos(self, line: int, col: int):
        self.lbl_cursor.setText(f"{_('Ln')} {line}, {_('Col')} {col}")

    def update_counts(self, words: int, chars: int, selected_chars: int = 0):
        self.lbl_counts.setText(f"{words:,} {_('words')}, {chars:,} {_('characters')}")
        if selected_chars > 0:
            self.lbl_selection.setText(f"({selected_chars:,} {_('selected')})")
        else:
            self.lbl_selection.setText("")

    def set_file_format(self, format_name: str):
        self.lbl_format.setText(format_name)

    def set_encoding(self, encoding_name: str):
        self.lbl_encoding.setText(encoding_name)

    def set_zoom(self, percent: int):
        self.btn_zoom.setText(f"{percent}%")
