# -*- coding: utf-8 -*-
"""
Vitre Videos - Home View (Ana Ekran)
Landing screen with recent videos grid, quick file/folder openers, search,
and drag-and-drop dropzone.
"""

import time
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QScrollArea, QFrame, QFileDialog, QGridLayout,
    QSizePolicy
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service

from ..backend.recent_manager import RecentManager
from ..backend.playlist_loader import SUPPORTED_VIDEO_EXTENSIONS


def _format_time(ms: int) -> str:
    """Formats milliseconds into hh:mm:ss or mm:ss."""
    total_seconds = max(0, int(ms // 1000))
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _format_size(size_bytes: int) -> str:
    """Formats byte size into readable MB / GB string."""
    if size_bytes <= 0:
        return ""
    mb = size_bytes / (1024 * 1024)
    if mb >= 1024:
        return f"{mb / 1024:.1f} GB"
    return f"{mb:.1f} MB"


class _RecentVideoCard(QFrame):
    clicked = Signal(Path)
    remove_requested = Signal(Path)

    def __init__(self, item: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.item = item
        self.filepath = Path(item.get("path", ""))
        self.setFixedSize(220, 190)
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover, True)
        self.setObjectName("recentVideoCard")

        self.setStyleSheet("""
            QFrame#recentVideoCard {
                background: rgba(255, 255, 255, 0.035);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 12px;
            }
            QFrame#recentVideoCard:hover {
                background: rgba(255, 255, 255, 0.07);
                border: 1px solid rgba(255, 255, 255, 0.16);
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # 1. Preview Container
        self.preview_box = QFrame(self)
        self.preview_box.setFixedHeight(115)
        self.preview_box.setStyleSheet("""
            background: rgba(0, 0, 0, 0.28);
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.04);
        """)
        prev_layout = QVBoxLayout(self.preview_box)
        prev_layout.setContentsMargins(8, 8, 8, 8)

        # Top row inside preview: remove button
        top_prev_row = QHBoxLayout()
        top_prev_row.setContentsMargins(0, 0, 0, 0)
        top_prev_row.addStretch(1)

        self.btn_remove = QPushButton(self.preview_box)
        self.btn_remove.setFixedSize(22, 22)
        self.btn_remove.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 12))
        self.btn_remove.setToolTip(_("Remove from Recents"))
        self.btn_remove.setStyleSheet("""
            QPushButton {
                background: rgba(0, 0, 0, 0.55);
                border-radius: 11px;
                border: none;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.85);
            }
        """)
        self.btn_remove.clicked.connect(lambda: self.remove_requested.emit(self.filepath))
        top_prev_row.addWidget(self.btn_remove)
        prev_layout.addLayout(top_prev_row)

        # Center video icon
        self.center_icon = QLabel(self.preview_box)
        self.center_icon.setAlignment(Qt.AlignCenter)
        self.center_icon.setPixmap(SvgIconHelper.pixmap("video", "#ffffff", 34))
        prev_layout.addWidget(self.center_icon, 1)

        # Bottom row inside preview: duration/position badge
        pos_ms = item.get("last_position_ms", 0)
        dur_ms = item.get("duration_ms", 0)
        badge_text = ""
        if dur_ms > 0:
            if pos_ms > 0:
                badge_text = f"{_format_time(pos_ms)} / {_format_time(dur_ms)}"
            else:
                badge_text = _format_time(dur_ms)
        elif pos_ms > 0:
            badge_text = _format_time(pos_ms)

        if badge_text:
            bot_prev_row = QHBoxLayout()
            bot_prev_row.setContentsMargins(0, 0, 0, 0)
            lbl_time = QLabel(badge_text, self.preview_box)
            lbl_time.setStyleSheet("""
                background: rgba(0, 0, 0, 0.75);
                color: #e2e8f0;
                font-size: 10px;
                font-weight: 600;
                padding: 2px 6px;
                border-radius: 4px;
            """)
            bot_prev_row.addWidget(lbl_time)
            bot_prev_row.addStretch(1)
            prev_layout.addLayout(bot_prev_row)

        layout.addWidget(self.preview_box)

        # 2. Text Info Row
        text_vbox = QVBoxLayout()
        text_vbox.setSpacing(2)

        self.lbl_title = QLabel(self.filepath.name, self)
        self.lbl_title.setStyleSheet("color: #ffffff; font-size: 12px; font-weight: 600;")
        self.lbl_title.setToolTip(str(self.filepath))
        text_vbox.addWidget(self.lbl_title)

        size_str = _format_size(item.get("size_bytes", 0))
        ext_str = self.filepath.suffix.upper().replace(".", "")
        sub_info = f"{ext_str} • {size_str}" if size_str else ext_str
        self.lbl_sub = QLabel(sub_info, self)
        self.lbl_sub.setStyleSheet("color: #94a3b8; font-size: 11px;")
        text_vbox.addWidget(self.lbl_sub)

        layout.addLayout(text_vbox)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.filepath)
            e.accept()
        else:
            super().mousePressEvent(e)


class HomeView(QWidget):
    video_opened = Signal(Path)
    folder_opened = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._recent_manager = RecentManager.instance()
        self._init_ui()
        self._recent_manager.recents_changed.connect(self.refresh_recents)

    @property
    def theme(self):
        p = self.parent()
        if p and hasattr(p, "theme") and p.theme:
            return p.theme
        w = self.window()
        if w and hasattr(w, "theme") and w.theme:
            return w.theme
        return None

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(36, 28, 36, 28)
        main_layout.setSpacing(22)

        # -------------------------------------------------------------
        # 1. Header Hero Area
        # -------------------------------------------------------------
        header_widget = QWidget(self)
        header_lay = QHBoxLayout(header_widget)
        header_lay.setContentsMargins(0, 0, 0, 0)
        header_lay.setSpacing(16)

        # App Icon Badge
        badge = QFrame(header_widget)
        badge.setFixedSize(50, 50)
        badge.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 12px;
        """)
        b_lay = QVBoxLayout(badge)
        b_lay.setContentsMargins(0, 0, 0, 0)
        b_lay.setAlignment(Qt.AlignCenter)
        b_icon = QLabel(badge)
        b_icon.setPixmap(SvgIconHelper.pixmap("video", "#ffffff", 28))
        b_lay.addWidget(b_icon)
        header_lay.addWidget(badge)

        # Title & Subtitle
        text_vbox = QVBoxLayout()
        text_vbox.setSpacing(3)
        self.lbl_hero_title = QLabel(_("Videos"), header_widget)
        self.lbl_hero_title.setStyleSheet("color: #ffffff; font-size: 22px; font-weight: 800;")
        self.lbl_hero_sub = QLabel(_("Watch and manage videos and movies"), header_widget)
        self.lbl_hero_sub.setStyleSheet("color: #94a3b8; font-size: 13px;")
        text_vbox.addWidget(self.lbl_hero_title)
        text_vbox.addWidget(self.lbl_hero_sub)
        header_lay.addLayout(text_vbox)

        header_lay.addStretch(1)

        # Quick Actions: Open Video & Open Folder
        self.btn_open_file = QPushButton(_("Open Video"), header_widget)
        self.btn_open_file.setFixedHeight(38)
        self.btn_open_file.setIcon(SvgIconHelper.icon("film", "#ffffff", 16))
        self.btn_open_file.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_open_file.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 0 18px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                border-color: rgba(255, 255, 255, 0.22);
            }
        """)
        self.btn_open_file.clicked.connect(self._on_open_file_clicked)
        header_lay.addWidget(self.btn_open_file)

        self.btn_open_folder = QPushButton(_("Open Folder"), header_widget)
        self.btn_open_folder.setFixedHeight(38)
        self.btn_open_folder.setIcon(SvgIconHelper.icon("folder", "#e2e8f0", 16))
        self.btn_open_folder.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_open_folder.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                color: #cbd5e1;
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.09);
                color: #ffffff;
            }
        """)
        self.btn_open_folder.clicked.connect(self._on_open_folder_clicked)
        header_lay.addWidget(self.btn_open_folder)

        main_layout.addWidget(header_widget)

        # -------------------------------------------------------------
        # 2. Search & Toolbar Filter Row
        # -------------------------------------------------------------
        search_row = QHBoxLayout()
        search_row.setSpacing(12)

        self.search_input = QLineEdit(self)
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText(_("Search recent videos..."))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                padding: 0 12px;
            }
            QLineEdit:focus {
                border-color: rgba(255, 255, 255, 0.25);
                background: rgba(255, 255, 255, 0.06);
            }
        """)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        search_row.addWidget(self.search_input, 1)

        self.btn_clear_recents = QPushButton(_("Clear Recent"), self)
        self.btn_clear_recents.setFixedHeight(36)
        self.btn_clear_recents.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_clear_recents.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                font-size: 12px;
                padding: 0 12px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.15);
                border-color: rgba(239, 68, 68, 0.4);
                color: #fca5a5;
            }
        """)
        self.btn_clear_recents.clicked.connect(self._recent_manager.clear_recents)
        search_row.addWidget(self.btn_clear_recents)

        main_layout.addLayout(search_row)

        # -------------------------------------------------------------
        # 3. Recent Videos Section / Grid
        # -------------------------------------------------------------
        self.lbl_recent_section = QLabel(_("Recent Videos"), self)
        self.lbl_recent_section.setStyleSheet("color: #e2e8f0; font-size: 14px; font-weight: 700;")
        main_layout.addWidget(self.lbl_recent_section)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                width: 6px;
                background: transparent;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.12);
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(255, 255, 255, 0.25);
            }
        """)

        self.grid_container = QWidget()
        self.grid_container.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 4, 0, 20)
        self.grid_layout.setSpacing(16)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.scroll_area.setWidget(self.grid_container)
        main_layout.addWidget(self.scroll_area, 1)

        # -------------------------------------------------------------
        # 4. Empty State Placeholder
        # -------------------------------------------------------------
        self.empty_widget = QWidget(self)
        empty_lay = QVBoxLayout(self.empty_widget)
        empty_lay.setAlignment(Qt.AlignCenter)
        empty_lay.setSpacing(12)

        icon_empty = QLabel(self.empty_widget)
        icon_empty.setAlignment(Qt.AlignCenter)
        icon_empty.setPixmap(SvgIconHelper.pixmap("film", "#475569", 64))
        empty_lay.addWidget(icon_empty)

        self.lbl_empty_title = QLabel(_("No recent videos"), self.empty_widget)
        self.lbl_empty_title.setAlignment(Qt.AlignCenter)
        self.lbl_empty_title.setStyleSheet("color: #94a3b8; font-size: 16px; font-weight: 600;")
        empty_lay.addWidget(self.lbl_empty_title)

        self.lbl_empty_sub = QLabel(_("Drop video files here or choose from above"), self.empty_widget)
        self.lbl_empty_sub.setAlignment(Qt.AlignCenter)
        self.lbl_empty_sub.setStyleSheet("color: #64748b; font-size: 13px;")
        empty_lay.addWidget(self.lbl_empty_sub)

        main_layout.addWidget(self.empty_widget, 1)

        self.refresh_recents()

    def refresh_recents(self, filter_query: str = ""):
        """Populates recent cards into grid."""
        # Clear existing cards
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        recents = self._recent_manager.get_recents()
        q = filter_query.strip().lower()
        if q:
            recents = [r for r in recents if q in r.get("title", "").lower()]

        if not recents:
            self.scroll_area.setVisible(False)
            self.btn_clear_recents.setVisible(False)
            self.empty_widget.setVisible(True)
            return

        self.scroll_area.setVisible(True)
        self.btn_clear_recents.setVisible(True)
        self.empty_widget.setVisible(False)

        # Calculate responsive column count
        avail_w = max(400, self.width() - 80)
        card_w = 220 + 16
        cols = max(1, avail_w // card_w)

        for i, item in enumerate(recents):
            row = i // cols
            col = i % cols
            card = _RecentVideoCard(item, self.grid_container)
            card.clicked.connect(self.video_opened)
            card.remove_requested.connect(self._recent_manager.remove_recent)
            self.grid_layout.addWidget(card, row, col)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.refresh_recents()

    def _on_search_text_changed(self, text: str):
        self.refresh_recents(filter_query=text)

    def _on_open_file_clicked(self):
        filters = (
            f"{_('All Supported Videos')} (*.mp4 *.mkv *.avi *.mov *.webm *.flv *.wmv *.m4v *.ts *.ogv *.3gp *.mpg *.mpeg);;"
            f"MP4 Video (*.mp4 *.m4v);;"
            f"Matroska Video (*.mkv);;"
            f"WebM Video (*.webm);;"
            f"AVI Video (*.avi);;"
            f"QuickTime Movie (*.mov);;"
            f"{_('All Files')} (*.*)"
        )
        title = _("Open Video")
        path = ""
        try:
            from src.vitre_shell.qvitre.dialog import QVitreFileDialog
            path, _filter = QVitreFileDialog.getOpenFileName(
                self,
                title,
                "",
                filters
            )
        except Exception:
            path, _filter = QFileDialog.getOpenFileName(
                self,
                title,
                "",
                filters
            )
        if path:
            self.video_opened.emit(Path(path))

    def _on_open_folder_clicked(self):
        title = _("Open Folder")
        folder = ""
        try:
            from src.vitre_shell.qvitre.dialog import QVitreFileDialog
            folder = QVitreFileDialog.getExistingDirectory(
                self,
                title,
                ""
            )
        except Exception:
            folder = QFileDialog.getExistingDirectory(
                self,
                title,
                ""
            )
        if folder:
            self.folder_opened.emit(Path(folder))

    # -------------------------------------------------------------
    # Drag and Drop
    # -------------------------------------------------------------

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                p = Path(u.toLocalFile())
                if p.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS or p.is_dir():
                    e.acceptProposedAction()
                    return
        e.ignore()

    def dropEvent(self, e):
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                p = Path(u.toLocalFile())
                if p.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS:
                    self.video_opened.emit(p)
                    e.acceptProposedAction()
                    return
                elif p.is_dir():
                    self.folder_opened.emit(p)
                    e.acceptProposedAction()
                    return

    def retranslate_ui(self):
        self.lbl_hero_title.setText(_("Videos"))
        self.lbl_hero_sub.setText(_("Watch and manage videos and movies"))
        self.btn_open_file.setText(_("Open Video"))
        self.btn_open_folder.setText(_("Open Folder"))
        self.search_input.setPlaceholderText(_("Search recent videos..."))
        self.btn_clear_recents.setText(_("Clear Recent"))
        self.lbl_recent_section.setText(_("Recent Videos"))
        self.lbl_empty_title.setText(_("No recent videos"))
        self.lbl_empty_sub.setText(_("Drop video files here or choose from above"))
