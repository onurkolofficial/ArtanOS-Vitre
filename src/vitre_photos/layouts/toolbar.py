# -*- coding: utf-8 -*-
"""
Vitre Photos - Toolbar
VitreCard tabanlı floating acrylic toolbar.
Üst çubuk düzeni:
  Sol:  Ana Sayfa | Yazdır | Paylaş
  Sağ: Sil | Döndür | Düzenle
Yazdır ve Paylaş butonları henüz işlevsiz (Vitre UI sistem diyalogları ile後に bağlanacak).
"""

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import QLabel, QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui import VitreCard, VitreButton, VitreLayout
from src.vitre_ui.core.theme import VitreTheme
from src.vitre_photos.core.constants import (
    PHOTO_TOOLBAR_HEIGHT,
    PHOTO_ACCENT,
    PHOTO_RADIUS_SM,
)


class PhotosToolbar(VitreCard):
    """
    Photos toolbar'u. Tüm eylemler sinyal üzerinden yayınlanır.
    """

    home_clicked = Signal()
    print_clicked = Signal()      # Henüz işlevsiz
    share_clicked = Signal()      # Henüz işlevsiz
    fullscreen_clicked = Signal()
    delete_clicked = Signal()
    rotate_clicked = Signal()
    edit_toggled = Signal(bool)
    filmstrip_toggled = Signal()  # Filmstrip aç/kapat
    info_toggled = Signal()       # Özellikler aç/kapat

    def __init__(self, parent=None):
        super().__init__(
            parent=parent,
            hoverable=False,
            variant="default",
            radius=PHOTO_RADIUS_SM,
            id="photosToolbar",
        )
        self.setFixedHeight(PHOTO_TOOLBAR_HEIGHT)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.is_edit_mode = False
        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _init_ui(self):
        self.lay = VitreLayout.horizontal(self, spacing=8, margins=(12, 0, 12, 0))

        # ------------------------------------------------------------------
        # Sol bölüm: Ana Sayfa | Yazdır | Paylaş
        # ------------------------------------------------------------------
        self.btn_home = self._create_btn(
            "home", _("Home Screen"), self.home_clicked
        )
        self.lay.addWidget(self.btn_home)

        self.lay.addSpacing(6)

        self.btn_print = self._create_btn(
            "print", _("Print"), self.print_clicked
        )
        self.btn_print.setEnabled(False)  # İşlevsiz - sonra eklenecek
        self.lay.addWidget(self.btn_print)

        self.lay.addSpacing(6)

        self.btn_share = self._create_btn(
            "share", _("Share"), self.share_clicked
        )
        self.btn_share.setEnabled(False)  # İşlevsiz - sonra eklenecek
        self.lay.addWidget(self.btn_share)

        self.lay.addSpacing(6)

        self.btn_fullscreen = self._create_btn(
            "maximize", _("Fullscreen"), self.fullscreen_clicked
        )
        self.lay.addWidget(self.btn_fullscreen)

        self.lay.addStretch(1)

        # ------------------------------------------------------------------
        # Sağ bölüm: Sil | Döndür | Filmstrip | Düzenle | Özellikler
        # ------------------------------------------------------------------
        self.btn_delete = self._create_btn(
            "delete", _("Delete"), self.delete_clicked, variant="danger"
        )
        self.lay.addWidget(self.btn_delete)

        self.lay.addSpacing(6)

        self.btn_rotate = self._create_btn(
            "rotate_right", _("Rotate"), self.rotate_clicked
        )
        self.lay.addWidget(self.btn_rotate)

        self.lay.addSpacing(6)

        self.btn_filmstrip = self._create_btn(
            "filmstrip", _("Filmstrip"), self.filmstrip_toggled
        )
        self.lay.addWidget(self.btn_filmstrip)

        self.lay.addSpacing(6)

        # Düzenle butonu: simge solda, yazı sağda
        self.btn_edit = self._create_toggle_btn_with_text(
            "edit", _("Edit"), self.edit_toggled
        )
        self.lay.addWidget(self.btn_edit)

        self.lay.addSpacing(6)

        self.btn_info = self._create_btn(
            "info", _("Özellikler"), self.info_toggled
        )
        self.lay.addWidget(self.btn_info)

    def _create_btn(
        self, icon_name: str, tooltip: str, callback, variant: str = "ghost"
    ) -> VitreButton:
        btn = VitreButton(
            parent=self,
            variant=variant,
            size="icon",
            id=f"photosBtn{icon_name}",
        )
        btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0", 14))
        btn.setIconSize(QSize(14, 14))
        btn.setToolTip(tooltip)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.clicked.connect(callback)
        return btn

    def _create_toggle_btn_with_text(
        self, icon_name: str, text: str, callback
    ) -> VitreButton:
        """Simge solda, yazı sağda olan toggle buton."""
        btn = VitreButton(
            parent=self,
            variant="ghost",
            size="md",
            id="photosBtnEdit",
            text=text,
        )
        btn.setCheckable(True)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0", 16))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(text)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.toggled.connect(callback)
        return btn

    def _toggle_edit_mode(self):
        """Toggle edit mode (used by Ctrl+E shortcut)."""
        self.is_edit_mode = not self.is_edit_mode
        self.btn_edit.setChecked(self.is_edit_mode)
        self.edit_toggled.emit(self.is_edit_mode)

    def retranslate_ui(self):
        self.btn_home.setToolTip(_("Home Screen"))
        self.btn_print.setToolTip(_("Print"))
        self.btn_share.setToolTip(_("Share"))
        self.btn_fullscreen.setToolTip(_("Fullscreen"))
        self.btn_delete.setToolTip(_("Delete"))
        self.btn_rotate.setToolTip(_("Rotate"))
        self.btn_filmstrip.setToolTip(_("Filmstrip"))
        self.btn_edit.setToolTip(_("Edit"))
        self.btn_info.setToolTip(_("Özellikler"))


__all__ = ["PhotosToolbar"]
