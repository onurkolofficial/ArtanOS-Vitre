# -*- coding: utf-8 -*-
"""
Vitre Videos - Playlist Drawer / Sidebar
Displays videos in current folder/playlist with search and quick jump.
"""

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QListWidget, QListWidgetItem
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class PlaylistSidebar(QFrame):
    """Collapsible right drawer displaying current folder/playlist."""

    item_selected = Signal(int)     # Emits index in playlist

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(280)
        self.setObjectName("playlistSidebar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#playlistSidebar {
                background: rgba(15, 23, 42, 0.94);
                border-left: 1px solid rgba(255, 255, 255, 0.10);
            }
            QLabel {
                color: #ffffff;
            }
            QLineEdit {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                color: #ffffff;
                padding: 4px 8px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: rgba(255, 255, 255, 0.20);
            }
            QListWidget {
                background: transparent;
                border: none;
                color: #e2e8f0;
                font-size: 12px;
            }
            QListWidget::item {
                height: 32px;
                border-radius: 6px;
                padding-left: 8px;
            }
            QListWidget::item:hover {
                background: rgba(255, 255, 255, 0.08);
            }
            QListWidget::item:selected {
                background: rgba(56, 189, 248, 0.25);
                color: #ffffff;
                font-weight: 600;
            }
        """)

        self._videos: List[Path] = []
        self._current_index: int = -1

        self._init_ui()

    def _init_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        # Header
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Playlist"), self)
        self.lbl_title.setStyleSheet("font-size: 14px; font-weight: 700;")
        top_row.addWidget(self.lbl_title)

        self.lbl_count = QLabel("0", self)
        self.lbl_count.setStyleSheet("color: #94a3b8; font-size: 12px;")
        top_row.addWidget(self.lbl_count)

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

        # Search Bar
        self.search_input = QLineEdit(self)
        self.search_input.setFixedHeight(30)
        self.search_input.setPlaceholderText(_("Search in playlist..."))
        self.search_input.textChanged.connect(self._filter_list)
        lay.addWidget(self.search_input)

        # List Widget
        self.list_widget = QListWidget(self)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        lay.addWidget(self.list_widget, 1)

    def set_playlist(self, videos: List[Path], current_index: int = -1):
        self._videos = list(videos)
        self._current_index = current_index
        self.lbl_count.setText(f"({len(self._videos)})")
        self._refresh_items()

    def set_current_index(self, index: int):
        self._current_index = index
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            real_idx = item.data(Qt.UserRole)
            if real_idx == index:
                self.list_widget.setCurrentItem(item)
                break

    def _refresh_items(self, query: str = ""):
        self.list_widget.clear()
        q = query.strip().lower()

        for idx, p in enumerate(self._videos):
            if q and q not in p.name.lower():
                continue
            item = QListWidgetItem(SvgIconHelper.icon("film", "#94a3b8", 14), p.name)
            item.setData(Qt.UserRole, idx)
            item.setToolTip(str(p))
            self.list_widget.addItem(item)
            if idx == self._current_index:
                self.list_widget.setCurrentItem(item)

    def _filter_list(self, text: str):
        self._refresh_items(query=text)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        real_idx = item.data(Qt.UserRole)
        if real_idx is not None:
            self.item_selected.emit(real_idx)
