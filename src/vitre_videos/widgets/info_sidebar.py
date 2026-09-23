# -*- coding: utf-8 -*-
"""
Vitre Videos - Video Information Sidebar
Displays technical metadata, duration, file size, and file path.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


def _format_time(ms: int) -> str:
    total_seconds = max(0, int(ms // 1000))
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _format_size(size_bytes: int) -> str:
    if size_bytes <= 0:
        return _("Unknown")
    mb = size_bytes / (1024 * 1024)
    if mb >= 1024:
        return f"{mb / 1024:.2f} GB ({size_bytes:,} bytes)"
    return f"{mb:.2f} MB ({size_bytes:,} bytes)"


class InfoSidebar(QFrame):
    """Drawer displaying video metadata and properties."""

    open_folder_requested = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(300)
        self.setObjectName("videoInfoSidebar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#videoInfoSidebar {
                background: rgba(15, 23, 42, 0.94);
                border-left: 1px solid rgba(255, 255, 255, 0.10);
            }
            QLabel {
                color: #ffffff;
            }
        """)

        self._current_path: Optional[Path] = None
        self._duration_ms: int = 0

        self._init_ui()

    def _init_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # Top Header
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        lbl_head = QLabel(_("Video Details"), self)
        lbl_head.setStyleSheet("font-size: 15px; font-weight: 700;")
        top_row.addWidget(lbl_head)
        top_row.addStretch(1)

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 12))
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.10);
            }
        """)
        self.btn_close.clicked.connect(lambda: self.setVisible(False))
        top_row.addWidget(self.btn_close)
        lay.addLayout(top_row)

        # Scroll Area for details
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        content = QWidget()
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(0, 4, 0, 4)
        c_lay.setSpacing(14)

        # Fields
        self.val_name = self._add_field(c_lay, _("File Name"))
        self.val_dur = self._add_field(c_lay, _("Duration"))
        self.val_size = self._add_field(c_lay, _("File Size"))
        self.val_format = self._add_field(c_lay, _("Format"))
        self.val_path = self._add_field(c_lay, _("Location"))

        c_lay.addStretch(1)

        # Button: Open in File Manager
        self.btn_open_folder = QPushButton(_("Open in File Manager"), self)
        self.btn_open_folder.setFixedHeight(34)
        self.btn_open_folder.setIcon(SvgIconHelper.icon("folder", "#cbd5e1", 16))
        self.btn_open_folder.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_open_folder.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
            }
        """)
        self.btn_open_folder.clicked.connect(self._on_open_folder)
        c_lay.addWidget(self.btn_open_folder)

        scroll.setWidget(content)
        lay.addWidget(scroll, 1)

    def _add_field(self, parent_layout: QVBoxLayout, label_text: str) -> QLabel:
        vbox = QVBoxLayout()
        vbox.setSpacing(2)
        lbl_k = QLabel(label_text, self)
        lbl_k.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 600;")
        vbox.addWidget(lbl_k)

        lbl_v = QLabel("—", self)
        lbl_v.setStyleSheet("color: #ffffff; font-size: 12px;")
        lbl_v.setWordWrap(True)
        lbl_v.setTextInteractionFlags(Qt.TextSelectableByMouse)
        vbox.addWidget(lbl_v)

        parent_layout.addLayout(vbox)
        return lbl_v

    def update_info(self, filepath: Optional[Path], duration_ms: int = 0):
        self._current_path = filepath
        self._duration_ms = duration_ms

        if not filepath:
            self.val_name.setText("—")
            self.val_dur.setText("—")
            self.val_size.setText("—")
            self.val_format.setText("—")
            self.val_path.setText("—")
            return

        p = Path(filepath)
        self.val_name.setText(p.name)
        self.val_dur.setText(_format_time(duration_ms) if duration_ms > 0 else _("Unknown"))

        size_bytes = 0
        try:
            if p.exists():
                size_bytes = p.stat().st_size
        except Exception:
            pass
        self.val_size.setText(_format_size(size_bytes))
        self.val_format.setText(p.suffix.upper().replace(".", "") + " Video")
        self.val_path.setText(str(p.parent))

    def _on_open_folder(self):
        if self._current_path:
            self.open_folder_requested.emit(self._current_path.parent)
