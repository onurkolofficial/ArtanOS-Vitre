# -*- coding: utf-8 -*-
"""
Image Information & EXIF Metadata Inspector Sidebar
Displays comprehensive file and camera metadata with quick actions.
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QApplication
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from ..backend.exif_reader import read_exif, format_exif_summary


class InfoSidebar(QFrame):
    set_wallpaper_requested = Signal(Path)
    open_folder_requested = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(290)
        self.setObjectName("infoSidebar")
        self.setStyleSheet("""
            QFrame#infoSidebar {
                background: rgba(15, 23, 42, 0.90);
                border-left: 1px solid rgba(255, 255, 255, 0.08);
            }
            QLabel {
                color: #e2e8f0;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 6px;
                color: #f1f5f9;
                font-size: 12px;
                font-weight: 600;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: rgba(56, 189, 248, 0.40);
            }
        """)

        self._current_path: Optional[Path] = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel(_("Image Info"), self)
        title.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc;")
        header.addWidget(title)
        header.addStretch(1)

        self.btn_close = QPushButton("✕", self)
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 12px; } QPushButton:hover { background: rgba(255,255,255,0.1); }")
        header.addWidget(self.btn_close)
        layout.addLayout(header)

        # Scroll Area for properties
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.c_layout = QVBoxLayout(self.container)
        self.c_layout.setContentsMargins(0, 0, 0, 0)
        self.c_layout.setSpacing(8)

        scroll.setWidget(self.container)
        layout.addWidget(scroll, 1)

        # Bottom Quick Action Buttons
        self.btn_set_wallpaper = QPushButton(_("Set as Wallpaper"), self)
        self.btn_set_wallpaper.setIcon(SvgIconHelper.icon("palette", "#ffffff", 16))
        self.btn_set_wallpaper.clicked.connect(self._on_set_wallpaper)
        layout.addWidget(self.btn_set_wallpaper)

        self.btn_open_folder = QPushButton(_("Open in File Manager"), self)
        self.btn_open_folder.setIcon(SvgIconHelper.icon("folder", "#cbd5e1", 16))
        self.btn_open_folder.clicked.connect(self._on_open_folder)
        layout.addWidget(self.btn_open_folder)

        self.btn_copy_path = QPushButton(_("Copy Path"), self)
        self.btn_copy_path.setIcon(SvgIconHelper.icon("copy", "#cbd5e1", 16))
        self.btn_copy_path.clicked.connect(self._on_copy_path)
        layout.addWidget(self.btn_copy_path)

    def update_info(self, filepath: Optional[Path], pixmap: Optional[Any] = None):
        self._current_path = filepath

        # Clear existing rows
        while self.c_layout.count():
            item = self.c_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not filepath or not filepath.exists():
            lbl = QLabel(_("No image loaded"), self.container)
            lbl.setStyleSheet("color: #64748b; font-style: italic;")
            self.c_layout.addWidget(lbl)
            self.c_layout.addStretch(1)
            return

        # 1. Basic File Info Section
        self._add_section_header(_("File Details"))
        self._add_kv_row(_("Name"), filepath.name)
        self._add_kv_row(_("Format"), filepath.suffix.upper().lstrip("."))

        try:
            stat = filepath.stat()
            size_bytes = stat.st_size
            if size_bytes > 1024 * 1024:
                size_str = f"{size_bytes / (1024 * 1024):.2f} MB"
            else:
                size_str = f"{size_bytes / 1024:.1f} KB"
            self._add_kv_row(_("File Size"), size_str)
        except Exception:
            pass

        if pixmap and hasattr(pixmap, "width") and hasattr(pixmap, "height"):
            w, h = pixmap.width(), pixmap.height()
            mp = (w * h) / 1000000.0
            self._add_kv_row(_("Dimensions"), f"{w} × {h}")
            if mp >= 0.1:
                self._add_kv_row(_("Megapixels"), f"{mp:.1f} MP")

        # 2. Camera & EXIF details
        exif_raw = read_exif(filepath)
        exif_fmt = format_exif_summary(exif_raw)
        if exif_fmt:
            self._add_section_header(_("Camera & EXIF"))
            for key, val in exif_fmt.items():
                self._add_kv_row(_(key), str(val))

        self.c_layout.addStretch(1)

    def _add_section_header(self, title: str):
        lbl = QLabel(title, self.container)
        lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase; margin-top: 6px;")
        self.c_layout.addWidget(lbl)

    def _add_kv_row(self, key: str, val: str):
        row = QHBoxLayout()
        k_lbl = QLabel(key, self.container)
        k_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 500;")
        v_lbl = QLabel(val, self.container)
        v_lbl.setStyleSheet("color: #f1f5f9; font-size: 12px; font-weight: 600;")
        v_lbl.setAlignment(Qt.AlignRight)
        v_lbl.setWordWrap(True)

        row.addWidget(k_lbl)
        row.addStretch(1)
        row.addWidget(v_lbl)
        self.c_layout.addLayout(row)

    def _on_set_wallpaper(self):
        if self._current_path:
            self.set_wallpaper_requested.emit(self._current_path)

    def _on_open_folder(self):
        if self._current_path:
            self.open_folder_requested.emit(self._current_path)

    def _on_copy_path(self):
        if self._current_path:
            QApplication.clipboard().setText(str(self._current_path))
            self.btn_copy_path.setText(_("✓ Copied!"))
            from PySide6.QtCore import QTimer
            QTimer.singleShot(1500, lambda: self.btn_copy_path.setText(_("Copy Path")))
