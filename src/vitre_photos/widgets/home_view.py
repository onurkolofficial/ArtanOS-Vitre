# -*- coding: utf-8 -*-
"""
Vitre Photos - Home View (Ana Ekran)
Landing screen displaying recent photos, quick file/folder openers, search,
and drag-and-drop dropzone.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Qt, QSize, Signal, QTimer
from PySide6.QtGui import QPixmap, QImage, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QScrollArea, QFrame, QFileDialog, QGridLayout,
    QSizePolicy
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service

from ..backend.recent_manager import RecentManager
from ..backend.gallery_loader import SUPPORTED_EXTENSIONS


class _RecentPhotoCard(QFrame):
    clicked = Signal(Path)
    remove_requested = Signal(Path)

    def __init__(self, item: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.item = item
        self.filepath = Path(item.get("path", ""))
        self.setFixedSize(190, 200)
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover, True)
        self.setObjectName("recentPhotoCard")

        self.setStyleSheet("""
            QFrame#recentPhotoCard {
                background: rgba(255, 255, 255, 0.035);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
            }
            QFrame#recentPhotoCard:hover {
                background: rgba(255, 255, 255, 0.07);
                border: 1px solid rgba(255, 255, 255, 0.20);
            }
            QLabel {
                background: transparent;
            }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        # Thumbnail Container
        self.thumb_lbl = QLabel(self)
        self.thumb_lbl.setFixedSize(174, 120)
        self.thumb_lbl.setAlignment(Qt.AlignCenter)
        self.thumb_lbl.setStyleSheet("""
            background: rgba(0, 0, 0, 0.35);
            border-radius: 6px;
        """)
        lay.addWidget(self.thumb_lbl)

        # Title Label
        self.title_lbl = QLabel(self.filepath.name, self)
        self.title_lbl.setStyleSheet("color: #f1f5f9; font-weight: 600; font-size: 12px;")
        self.title_lbl.setToolTip(str(self.filepath))
        # Elide text if too long
        metrics = self.title_lbl.fontMetrics()
        elided = metrics.elidedText(self.filepath.name, Qt.ElideMiddle, 170)
        self.title_lbl.setText(elided)
        lay.addWidget(self.title_lbl)

        # Info row (Dimensions • Size)
        w = item.get("width", 0)
        h = item.get("height", 0)
        sz_bytes = item.get("size", 0)
        if sz_bytes > 1024 * 1024:
            sz_str = f"{sz_bytes / (1024 * 1024):.1f} MB"
        else:
            sz_str = f"{max(1, sz_bytes // 1024)} KB"

        dim_str = f"{w} × {h}" if (w > 0 and h > 0) else self.filepath.suffix.upper().lstrip(".")
        self.info_lbl = QLabel(f"{dim_str}  •  {sz_str}", self)
        self.info_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        lay.addWidget(self.info_lbl)

        # Load thumbnail asynchronously or lazily
        QTimer.singleShot(10, self._load_thumbnail)

    def _load_thumbnail(self):
        if not self.filepath.exists():
            return
        try:
            img = QImage(str(self.filepath))
            if not img.isNull():
                scaled = img.scaled(
                    174, 120,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.thumb_lbl.setPixmap(QPixmap.fromImage(scaled))
            else:
                self.thumb_lbl.setPixmap(SvgIconHelper.pixmap("image", "#64748b", 32))
        except Exception:
            self.thumb_lbl.setPixmap(SvgIconHelper.pixmap("image", "#64748b", 32))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.filepath)
            e.accept()
        else:
            super().mousePressEvent(e)


class HomeView(QWidget):
    photo_opened = Signal(Path)
    folder_opened = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._recent_manager = RecentManager.instance()
        self._init_ui()
        self._recent_manager.recents_changed.connect(self.refresh_recents)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(20)

        # -------------------------------------------------------------
        # 1. Header Hero Area
        # -------------------------------------------------------------
        header_widget = QWidget(self)
        header_lay = QHBoxLayout(header_widget)
        header_lay.setContentsMargins(0, 0, 0, 0)
        header_lay.setSpacing(16)

        # App Icon Badge
        badge = QFrame(header_widget)
        badge.setFixedSize(48, 48)
        badge.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 12px;
        """)
        b_lay = QVBoxLayout(badge)
        b_lay.setContentsMargins(0, 0, 0, 0)
        b_lay.setAlignment(Qt.AlignCenter)
        b_icon = QLabel(badge)
        b_icon.setPixmap(SvgIconHelper.pixmap("image", "#ffffff", 28))
        b_lay.addWidget(b_icon)
        header_lay.addWidget(badge)

        # Title & Subtitle
        text_vbox = QVBoxLayout()
        text_vbox.setSpacing(2)
        self.lbl_hero_title = QLabel(_("Photos"), header_widget)
        self.lbl_hero_title.setStyleSheet("color: #ffffff; font-size: 22px; font-weight: 800;")
        text_vbox.addWidget(self.lbl_hero_title)

        self.lbl_hero_sub = QLabel(_("View and edit photos and images"), header_widget)
        self.lbl_hero_sub.setStyleSheet("color: #94a3b8; font-size: 13px;")
        text_vbox.addWidget(self.lbl_hero_sub)
        header_lay.addLayout(text_vbox)

        header_lay.addStretch(1)

        # Action Buttons
        self.btn_open_file = QPushButton(_("Open Photo"), header_widget)
        self.btn_open_file.setFixedHeight(38)
        self.btn_open_file.setIcon(SvgIconHelper.icon("folder", "#ffffff", 16))
        self.btn_open_file.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_open_file.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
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
        self.btn_open_folder.setIcon(SvgIconHelper.icon("grid", "#e2e8f0", 16))
        self.btn_open_folder.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_open_folder.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                color: #f1f5f9;
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.16);
            }
        """)
        self.btn_open_folder.clicked.connect(self._on_open_folder_clicked)
        header_lay.addWidget(self.btn_open_folder)

        main_layout.addWidget(header_widget)

        # -------------------------------------------------------------
        # 2. Search & Filter Bar
        # -------------------------------------------------------------
        filter_widget = QWidget(self)
        filter_lay = QHBoxLayout(filter_widget)
        filter_lay.setContentsMargins(0, 0, 0, 0)
        filter_lay.setSpacing(12)

        self.search_input = QLineEdit(filter_widget)
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText(_("Search recent photos..."))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 8px;
                color: #f8fafc;
                font-size: 13px;
                padding: 0 12px;
            }
            QLineEdit:focus {
                border: 1px solid rgba(255, 255, 255, 0.24);
                background: rgba(255, 255, 255, 0.07);
            }
        """)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        filter_lay.addWidget(self.search_input)

        self.btn_clear_recents = QPushButton(_("Clear Recent"), filter_widget)
        self.btn_clear_recents.setFixedHeight(36)
        self.btn_clear_recents.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_clear_recents.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid rgba(239, 68, 68, 0.3);
                border-radius: 8px;
                color: #f87171;
                font-size: 12px;
                font-weight: 600;
                padding: 0 12px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.2);
            }
        """)
        self.btn_clear_recents.clicked.connect(self._recent_manager.clear_recents)
        filter_lay.addWidget(self.btn_clear_recents)

        main_layout.addWidget(filter_widget)

        # -------------------------------------------------------------
        # 3. Recent Section Header & Scroll Area
        # -------------------------------------------------------------
        self.lbl_recent_section = QLabel(_("Recent Photos"), self)
        self.lbl_recent_section.setStyleSheet("color: #cbd5e1; font-weight: 700; font-size: 14px;")
        main_layout.addWidget(self.lbl_recent_section)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: rgba(15, 23, 42, 0.5);
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.2);
                border-radius: 3px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.cards_container)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(14)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.scroll_area.setWidget(self.cards_container)
        main_layout.addWidget(self.scroll_area, 1)

        # -------------------------------------------------------------
        # 4. Empty State Box (when no recent files)
        # -------------------------------------------------------------
        self.empty_box = QFrame(self)
        self.empty_box.setObjectName("emptyBox")
        self.empty_box.setStyleSheet("""
            QFrame#emptyBox {
                background: rgba(255, 255, 255, 0.02);
                border: 2px dashed rgba(255, 255, 255, 0.10);
                border-radius: 14px;
            }
        """)
        empty_vbox = QVBoxLayout(self.empty_box)
        empty_vbox.setContentsMargins(40, 60, 40, 60)
        empty_vbox.setSpacing(12)
        empty_vbox.setAlignment(Qt.AlignCenter)

        empty_icon = QLabel(self.empty_box)
        empty_icon.setPixmap(SvgIconHelper.pixmap("image", "#475569", 64))
        empty_icon.setAlignment(Qt.AlignCenter)
        empty_vbox.addWidget(empty_icon)

        self.lbl_empty_title = QLabel(_("No recent photos"), self.empty_box)
        self.lbl_empty_title.setStyleSheet("color: #94a3b8; font-size: 16px; font-weight: 700;")
        self.lbl_empty_title.setAlignment(Qt.AlignCenter)
        empty_vbox.addWidget(self.lbl_empty_title)

        self.lbl_empty_sub = QLabel(_("Drop images here or choose from above"), self.empty_box)
        self.lbl_empty_sub.setStyleSheet("color: #64748b; font-size: 13px;")
        self.lbl_empty_sub.setAlignment(Qt.AlignCenter)
        empty_vbox.addWidget(self.lbl_empty_sub)

        main_layout.addWidget(self.empty_box, 1)

        # Initial load
        self.refresh_recents()

    def refresh_recents(self, filter_query: str = ""):
        # Clear existing card widgets
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        all_recents = self._recent_manager.get_recents()
        q = (filter_query or self.search_input.text()).strip().lower()
        if q:
            all_recents = [it for it in all_recents if q in it.get("name", "").lower()]

        if not all_recents:
            self.scroll_area.setVisible(False)
            self.btn_clear_recents.setEnabled(False)
            self.empty_box.setVisible(True)
            return

        self.scroll_area.setVisible(True)
        self.btn_clear_recents.setEnabled(True)
        self.empty_box.setVisible(False)

        # Populate grid (e.g. 4-5 columns responsive)
        cols = max(1, min(6, (self.width() - 80) // 204)) if self.width() > 200 else 4
        for i, item in enumerate(all_recents):
            card = _RecentPhotoCard(item, self.cards_container)
            card.clicked.connect(self.photo_opened.emit)
            row = i // cols
            col = i % cols
            self.grid_layout.addWidget(card, row, col)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # Re-flow cards if needed
        self.refresh_recents()

    def _on_search_text_changed(self, text: str):
        self.refresh_recents(filter_query=text)

    @property
    def theme(self):
        p = self.parent()
        if p and hasattr(p, "theme") and p.theme:
            return p.theme
        w = self.window()
        if w and hasattr(w, "theme") and w.theme:
            return w.theme
        return None

    def _on_open_file_clicked(self):
        filters = (
            f"{_('All Supported Images')} (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.svg *.ico *.tiff *.tif *.jfif);;"
            f"{_('PNG Image')} (*.png);;"
            f"{_('JPEG Image')} (*.jpg *.jpeg *.jfif);;"
            f"{_('WebP Image')} (*.webp);;"
            f"{_('GIF Animation')} (*.gif);;"
            f"{_('BMP Image')} (*.bmp);;"
            f"{_('SVG Vector')} (*.svg);;"
            f"{_('All Files')} (*.*)"
        )
        title = _("Open Photo")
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
            self.photo_opened.emit(Path(path))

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

    def retranslate_ui(self):
        self.lbl_hero_title.setText(_("Photos"))
        self.lbl_hero_sub.setText(_("View and edit photos and images"))
        self.btn_open_file.setText(_("Open Photo"))
        self.btn_open_folder.setText(_("Open Folder"))
        self.search_input.setPlaceholderText(_("Search recent photos..."))
        self.btn_clear_recents.setText(_("Clear Recent"))
        self.lbl_recent_section.setText(_("Recent Photos"))
        self.lbl_empty_title.setText(_("No recent photos"))
        self.lbl_empty_sub.setText(_("Drop images here or choose from above"))

    # Drag and Drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            path = Path(urls[0].toLocalFile())
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                self.photo_opened.emit(path)
            elif path.is_dir():
                self.folder_opened.emit(path)
