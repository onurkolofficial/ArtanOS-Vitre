# -*- coding: utf-8 -*-
"""
Vitre Photos - Header Bar
VitreHeaderBar tabanlı standart ArtanOS başlık çubuğu. Uygulama simgesi,
başlık, dosya adı (subtitle alanında) ve pencere kontrol düğmeleri içerir.
"""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.surfaces.headerbar import VitreHeaderBar
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_photos.core.constants import PHOTO_HEADERBAR_HEIGHT


class PhotosHeaderBar(VitreHeaderBar):
    """
    Photos uygulaması için özelleştirilmiş VitreHeaderBar.
    Dosya adını alt başlık (subtitle) alanında gösterir.
    """

    def __init__(
        self,
        window=None,
        title: str = _("Photos"),
        icon_name: str = "image",
        parent=None,
        id: Optional[str] = None,
    ):
        super().__init__(
            window=window,
            title=title,
            icon_name=icon_name,
            parent=parent,
            id=id or "photosHeaderBar",
        )
        self.setFixedHeight(PHOTO_HEADERBAR_HEIGHT)

        # Subtitle etiketini dosya adı için etkinleştir
        self.subtitle_lbl.setVisible(True)
        self.subtitle_lbl.setStyleSheet(
            "color: #94a3b8; font-size: 11px; font-weight: 500;"
        )
        self.subtitle_lbl.setText("")

    def set_file_name(self, file_name: str):
        """Görüntülenen dosya adını günceller."""
        if file_name:
            self.subtitle_lbl.setText(f"—  {file_name}")
        else:
            self.subtitle_lbl.setText("")


__all__ = ["PhotosHeaderBar"]
