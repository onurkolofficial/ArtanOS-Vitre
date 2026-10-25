# -*- coding: utf-8 -*-
"""
Vitre Notepad - Markdown Live Preview Widget
Provides a beautifully styled, real-time Markdown preview pane with VitreTheme reactivity.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextBrowser, QFrame
)
from src.vitre_shell.core.i18n import _
from src.vitre_ui import SvgIconHelper, VitreTheme, VitrePalette, Colors, apply_vitre_scrollbar_style


class MarkdownPreviewWidget(QFrame):
    """
    Real-time interactive Markdown preview pane with Vitre styling.
    """
    closed = Signal()

    def __init__(self, parent=None, is_dark: bool = True):
        super().__init__(parent)
        self.is_dark = is_dark
        self.setObjectName("markdownPreviewWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumWidth(260)

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Header bar
        self.header = QFrame(self)
        self.header.setObjectName("previewHeader")
        self.header.setFixedHeight(34)
        h_lay = QHBoxLayout(self.header)
        h_lay.setContentsMargins(12, 0, 8, 0)
        h_lay.setSpacing(6)

        icon_lbl = QLabel(self.header)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("markdown", "#38bdf8", 14))
        h_lay.addWidget(icon_lbl)

        self.title_lbl = QLabel(_("Markdown Preview"), self.header)
        self.title_lbl.setStyleSheet("font-weight: 600; font-size: 11px;")
        h_lay.addWidget(self.title_lbl)

        h_lay.addStretch(1)

        self.btn_close = QPushButton(self.header)
        self.btn_close.setFixedSize(22, 22)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 10))
        self.btn_close.setToolTip(_("Close Preview"))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.clicked.connect(self.closed.emit)
        h_lay.addWidget(self.btn_close)

        lay.addWidget(self.header)

        # Text Browser for Markdown
        self.browser = QTextBrowser(self)
        self.browser.setObjectName("previewBrowser")
        self.browser.setOpenExternalLinks(True)
        self.browser.setAttribute(Qt.WA_TranslucentBackground, True)
        if self.browser.viewport():
            self.browser.viewport().setAttribute(Qt.WA_TranslucentBackground, True)

        apply_vitre_scrollbar_style(self.browser.verticalScrollBar())
        apply_vitre_scrollbar_style(self.browser.horizontalScrollBar())

        lay.addWidget(self.browser, 1)

    def apply_palette(self, palette: VitrePalette):
        self.is_dark = (palette.mode.value == "dark")
        header_bg = Colors.to_rgba(palette.bg_surface, 0.40)
        border = palette.border
        text_color = palette.text_primary
        body_bg = "transparent"

        self.setStyleSheet(f"""
            QFrame#markdownPreviewWidget {{
                background: {body_bg};
                border-left: 1px solid {border};
            }}
            QFrame#previewHeader {{
                background: {header_bg};
                border-bottom: 1px solid {border};
            }}
            QLabel {{
                color: {text_color};
            }}
            QPushButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.20);
                border: 1px solid rgba(239, 68, 68, 0.40);
            }}
            QTextBrowser#previewBrowser {{
                background: transparent;
                color: {text_color};
                border: none;
                padding: 12px 16px;
            }}
        """)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        self.apply_palette(VitreTheme.current())

    def update_markdown(self, markdown_text: str):
        """Renders raw Markdown into rich HTML."""
        self.browser.setMarkdown(markdown_text)
