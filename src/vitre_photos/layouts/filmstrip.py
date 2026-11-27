# -*- coding: utf-8 -*-
"""
Vitre Photos - Filmstrip / Thumbnail Gallery
Altta yatay olarak kaydırılabilir küçük resim şeridi. Aktif öge vurgulanır.
"""

from pathlib import Path
from typing import List, Optional
from PySide6.QtCore import Qt, QSize, Signal, QPoint
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QLabel, QPushButton, QFrame, QWidget
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QBrush

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import VitreCard, VitreLayout, VitreButton
from src.vitre_photos.core.gallery_loader import GalleryLoader
from src.vitre_photos.core.constants import (
    PHOTO_FILMSTRIP_HEIGHT,
    PHOTO_ACCENT,
    PHOTO_RADIUS_SM,
    PHOTO_SPACING_SM,
    PHOTO_SPACING_MD,
)


class ThumbnailCard(QPushButton):
    """Tek bir küçük resim kartı."""

    def __init__(self, filepath: Path, index: int, parent=None):
        super().__init__(parent)
        self.filepath = filepath
        self.index = index
        self.setFixedSize(76, 56)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(filepath.name)
        self.setObjectName("filmstripThumbnailCard")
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
            scaled = self._pixmap.scaled(
                self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            ox = (self.width() - scaled.width()) // 2
            oy = (self.height() - scaled.height()) // 2
            painter.drawPixmap(ox, oy, scaled)
        else:
            # Placeholder icon
            icon_pm = SvgIconHelper.pixmap("image", "#64748b", 20)
            painter.drawPixmap((self.width() - 20) // 2, (self.height() - 20) // 2, icon_pm)

        # Border / Active Highlight
        if self._is_active:
            painter.setPen(QPen(QColor(PHOTO_ACCENT), 2.5))
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(r.adjusted(1, 1, -1, -1), 3, 3)

        painter.end()


class FilmstripWidget(VitreCard):
    item_selected = Signal(int)

    def __init__(self, loader: GalleryLoader, parent=None):
        super().__init__(
            parent=parent,
            hoverable=False,
            variant="default",
            radius=PHOTO_RADIUS_SM,
            id="photosFilmstrip",
        )
        self.setFixedHeight(PHOTO_FILMSTRIP_HEIGHT)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.loader = loader
        self.cards: List[ThumbnailCard] = []

        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        self.lay = VitreLayout.horizontal(
            self, spacing=PHOTO_SPACING_SM, margins=(8, 6, 8, 6)
        )

        # Left scroll button
        self.btn_scroll_left = self._create_scroll_btn("chevron_left", self._scroll_left)
        self.lay.addWidget(self.btn_scroll_left)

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
        self.container_layout.setSpacing(PHOTO_SPACING_SM)
        self.container_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.scroll_area.setWidget(self.container)
        self.lay.addWidget(self.scroll_area, 1)

        # Right scroll button
        self.btn_scroll_right = self._create_scroll_btn("chevron_right", self._scroll_right)
        self.lay.addWidget(self.btn_scroll_right)

    def _create_scroll_btn(self, icon_name: str, callback) -> VitreButton:
        btn = VitreButton(
            parent=self,
            variant="ghost",
            size="sm",
            id=f"filmstripBtn{icon_name}",
        )
        btn.setFixedSize(28, 48)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#94a3b8", 14))
        btn.setIconSize(QSize(14, 14))
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(callback)
        return btn

    def _connect_signals(self):
        self.loader.images_changed.connect(self._on_images_changed)
        self.loader.current_index_changed.connect(self._on_current_index_changed)
        self.loader.thumbnail_ready.connect(self._on_thumbnail_ready)

    def _on_images_changed(self, images: List[Path]):
        for c in self.cards:
            c.deleteLater()
        self.cards.clear()

        for idx, img_path in enumerate(images):
            card = ThumbnailCard(img_path, idx, self.container)
            card.clicked.connect(lambda checked=False, i=idx: self.item_selected.emit(i))
            self.container_layout.addWidget(card)
            self.cards.append(card)

            pm = self.loader.request_thumbnail(img_path)
            if pm:
                card.set_thumbnail(pm)

        self._on_current_index_changed(self.loader.current_index, self.loader.current_path)

    def _on_current_index_changed(self, index: int, path: Optional[Path]):
        for idx, c in enumerate(self.cards):
            is_active = idx == index
            c.set_active(is_active)
            if is_active:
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


__all__ = ["FilmstripWidget", "ThumbnailCard"]
