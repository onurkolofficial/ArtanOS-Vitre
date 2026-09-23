# -*- coding: utf-8 -*-
"""
Bottom Filmstrip / Thumbnail Gallery Widget
Displays a smooth horizontal scroll of thumbnails with active item highlighting.
"""

from pathlib import Path
from typing import List, Optional
from PySide6.QtCore import Qt, QSize, Signal, QPoint
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QScrollArea, QLabel, QPushButton, QFrame
)
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QBrush

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from ..backend.gallery_loader import GalleryLoader


class ThumbnailCard(QPushButton):
    def __init__(self, filepath: Path, index: int, parent=None):
        super().__init__(parent)
        self.filepath = filepath
        self.index = index
        self.setFixedSize(76, 56)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(filepath.name)
        self._is_active = False
        self._pixmap: Optional[QPixmap] = None

    def set_active(self, active: bool):
        if self._is_active != active:
            self._is_active = active
            self.update()

    def set_thumbnail(self, pixmap: QPixmap):
        self._pixmap = pixmap
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        r = self.rect()

        # Background
        painter.fillRect(r, QColor("#1e293b"))

        # Thumbnail image centered
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            ox = (self.width() - scaled.width()) // 2
            oy = (self.height() - scaled.height()) // 2
            painter.drawPixmap(ox, oy, scaled)
        else:
            # Placeholder icon
            icon_pm = SvgIconHelper.pixmap("image", "#64748b", 20)
            painter.drawPixmap((self.width() - 20) // 2, (self.height() - 20) // 2, icon_pm)

        # Border / Active Highlight
        if self._is_active:
            painter.setPen(QPen(QColor("#38bdf8"), 2.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(r.adjusted(1, 1, -1, -1), 3, 3)
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(r.adjusted(0, 0, -1, -1), 3, 3)

        painter.end()


class FilmstripWidget(QFrame):
    item_selected = Signal(int)
    toggle_requested = Signal()

    def __init__(self, loader: GalleryLoader, parent=None):
        super().__init__(parent)
        self.loader = loader
        self.setFixedHeight(74)
        self.setObjectName("filmstripWidget")
        self.setStyleSheet("""
            QFrame#filmstripWidget {
                background: rgba(15, 23, 42, 0.85);
                border-top: 1px solid rgba(255, 255, 255, 0.12);
            }
        """)

        self.cards: List[ThumbnailCard] = []

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(8, 6, 8, 6)
        main_layout.setSpacing(6)

        # Left scroll button
        self.btn_scroll_left = QPushButton(self)
        self.btn_scroll_left.setFixedSize(28, 48)
        self.btn_scroll_left.setIcon(SvgIconHelper.icon("chevron_left", "#94a3b8", 14))
        self.btn_scroll_left.setStyleSheet("QPushButton { background: rgba(255,255,255,0.06); border-radius: 4px; border: none; } QPushButton:hover { background: rgba(56, 189, 248, 0.2); }")
        self.btn_scroll_left.clicked.connect(self._scroll_left)
        main_layout.addWidget(self.btn_scroll_left)

        # Scroll Area
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setFixedHeight(60)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.container_layout = QHBoxLayout(self.container)
        self.container_layout.setContentsMargins(0, 0, 0, 0)
        self.container_layout.setSpacing(6)
        self.container_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.scroll_area.setWidget(self.container)
        main_layout.addWidget(self.scroll_area, 1)

        # Right scroll button
        self.btn_scroll_right = QPushButton(self)
        self.btn_scroll_right.setFixedSize(28, 48)
        self.btn_scroll_right.setIcon(SvgIconHelper.icon("chevron_right", "#94a3b8", 14))
        self.btn_scroll_right.setStyleSheet("QPushButton { background: rgba(255,255,255,0.06); border-radius: 4px; border: none; } QPushButton:hover { background: rgba(56, 189, 248, 0.2); }")
        self.btn_scroll_right.clicked.connect(self._scroll_right)
        main_layout.addWidget(self.btn_scroll_right)

        # Connect loader signals
        self.loader.images_changed.connect(self._on_images_changed)
        self.loader.current_index_changed.connect(self._on_current_index_changed)
        self.loader.thumbnail_ready.connect(self._on_thumbnail_ready)

    def _on_images_changed(self, images: List[Path]):
        # Clear existing
        for c in self.cards:
            c.deleteLater()
        self.cards.clear()

        # Build cards
        for idx, img_path in enumerate(images):
            card = ThumbnailCard(img_path, idx, self.container)
            card.clicked.connect(lambda checked=False, i=idx: self.item_selected.emit(i))
            self.container_layout.addWidget(card)
            self.cards.append(card)

            # Request thumbnail
            pm = self.loader.request_thumbnail(img_path)
            if pm:
                card.set_thumbnail(pm)

        self._on_current_index_changed(self.loader.current_index, self.loader.current_path)

    def _on_current_index_changed(self, index: int, path: Optional[Path]):
        for idx, c in enumerate(self.cards):
            is_active = (idx == index)
            c.set_active(is_active)
            if is_active:
                # Ensure visible in scroll area
                self.scroll_area.ensureWidgetVisible(c, 40, 0)

    def _on_thumbnail_ready(self, path: Path, pixmap: QPixmap):
        for c in self.cards:
            if c.filepath == path:
                c.set_thumbnail(pixmap)
                break

    def _scroll_left(self):
        sb = self.scroll_area.horizontalScrollBar()
        sb.setValue(sb.value() - 240)

    def _scroll_right(self):
        sb = self.scroll_area.horizontalScrollBar()
        sb.setValue(sb.value() + 240)
