# -*- coding: utf-8 -*-
"""
Vitre Notepad - Markdown Live Preview Widget
Provides a beautifully styled, real-time Markdown preview pane.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextBrowser, QFrame
)
from PySide6.QtGui import QTextDocument

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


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
        self.apply_theme(is_dark)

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
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.25);
            }
        """)
        self.btn_close.clicked.connect(self.closed.emit)
        h_lay.addWidget(self.btn_close)

        lay.addWidget(self.header)

        # Content Browser
        self.browser = QTextBrowser(self)
        self.browser.setObjectName("previewBrowser")
        self.browser.setAttribute(Qt.WA_TranslucentBackground, True)
        if self.browser.viewport():
            self.browser.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.browser.setOpenExternalLinks(True)
        self.browser.setFrameShape(QFrame.NoFrame)
        lay.addWidget(self.browser, 1)

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if is_dark:
            border_color = "rgba(255, 255, 255, 0.10)"
            header_bg = "rgba(18, 24, 38, 0.50)"
            browser_bg = "rgba(13, 17, 26, 0.40)"
            text_color = "#e2e8f0"
            code_bg = "rgba(255, 255, 255, 0.08)"
            code_border = "rgba(255, 255, 255, 0.12)"
            quote_color = "#94a3b8"
            quote_border = "#38bdf8"
            h_color = "#38bdf8"
            link_color = "#60a5fa"
            table_border = "rgba(255, 255, 255, 0.15)"
            table_header_bg = "rgba(255, 255, 255, 0.06)"
        else:
            border_color = "rgba(0, 0, 0, 0.09)"
            header_bg = "rgba(244, 245, 248, 0.60)"
            browser_bg = "rgba(255, 255, 255, 0.50)"
            text_color = "#0f172a"
            code_bg = "rgba(0, 0, 0, 0.05)"
            code_border = "rgba(0, 0, 0, 0.08)"
            quote_color = "#475569"
            quote_border = "#0284c7"
            h_color = "#0369a1"
            link_color = "#2563eb"
            table_border = "rgba(0, 0, 0, 0.12)"
            table_header_bg = "rgba(0, 0, 0, 0.04)"

        self.setStyleSheet(f"""
            QFrame#markdownPreviewWidget {{
                background: {browser_bg};
                border-left: 1px solid {border_color};
            }}
            QFrame#previewHeader {{
                background: {header_bg};
                border-bottom: 1px solid {border_color};
            }}
            QTextBrowser#previewBrowser {{
                background: transparent;
                color: {text_color};
                padding: 14px 18px;
                font-family: 'Inter', 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
                font-size: 13px;
                line-height: 1.6;
            }}
        """)

        # CSS to inject into QTextBrowser document
        self._css = f"""
            body {{
                color: {text_color};
                font-family: 'Inter', 'Segoe UI', sans-serif;
                font-size: 13px;
                line-height: 1.6;
            }}
            h1, h2, h3, h4, h5, h6 {{
                color: {h_color};
                font-weight: 700;
                margin-top: 14px;
                margin-bottom: 8px;
            }}
            h1 {{ font-size: 20px; border-bottom: 1px solid {border_color}; padding-bottom: 4px; }}
            h2 {{ font-size: 17px; border-bottom: 1px solid {border_color}; padding-bottom: 3px; }}
            h3 {{ font-size: 15px; }}
            h4 {{ font-size: 13px; }}
            p {{ margin-bottom: 8px; }}
            a {{ color: {link_color}; text-decoration: none; }}
            code {{
                background-color: {code_bg};
                color: #f43f5e;
                font-family: 'Fira Code', 'Cascadia Code', monospace;
                font-size: 12px;
                border-radius: 4px;
                padding: 2px 4px;
            }}
            pre {{
                background-color: {code_bg};
                border: 1px solid {code_border};
                border-radius: 6px;
                padding: 10px;
                font-family: 'Fira Code', monospace;
                font-size: 12px;
                overflow-x: auto;
            }}
            blockquote {{
                border-left: 3px solid {quote_border};
                margin-left: 0;
                padding-left: 12px;
                color: {quote_color};
                font-style: italic;
            }}
            table {{
                border-collapse: collapse;
                width: 100%;
                margin: 10px 0;
            }}
            th, td {{
                border: 1px solid {table_border};
                padding: 6px 10px;
                text-align: left;
            }}
            th {{
                background-color: {table_header_bg};
                font-weight: 600;
            }}
            ul, ol {{
                padding-left: 20px;
                margin-bottom: 8px;
            }}
            li {{
                margin-bottom: 3px;
            }}
            hr {{
                border: 0;
                height: 1px;
                background-color: {border_color};
                margin: 16px 0;
            }}
        """
        self.browser.document().setDefaultStyleSheet(self._css)

    def render_markdown(self, markdown_text: str):
        """Renders given Markdown text into the browser."""
        doc = QTextDocument(self)
        doc.setDefaultStyleSheet(self._css)
        doc.setMarkdown(markdown_text)
        self.browser.setDocument(doc)
