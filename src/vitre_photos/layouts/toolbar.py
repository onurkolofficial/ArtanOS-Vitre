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
from PySide6.QtWidgets import QLabel, QWidget, QHBoxLayout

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

    # Düzenleme modu butonları
    save_clicked = Signal()
    save_as_clicked = Signal()
    undo_clicked = Signal()
    redo_clicked = Signal()
    rotate_left_clicked = Signal()
    rotate_right_clicked = Signal()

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
        self._is_fullscreen = False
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

        # ---- Sol bölüm (view modu butonları): düzenleme modunda gizlenir ----
        self._view_left_buttons = [
            self.btn_home, self.btn_print, self.btn_share, self.btn_fullscreen,
        ]

        # ---- Düzenleme modu butonları (container içinde, ilk başta gizli) ----
        # Container kullanılmasının sebebi: butonlar gizlendiğinde aradaki
        # boşluklar (spacing) de kaybolsun, tek bir widget olarak gizlensin.
        self._edit_container = QWidget(self)
        self._edit_container.setStyleSheet("background: transparent;")
        _edit_lay = QHBoxLayout(self._edit_container)
        _edit_lay.setContentsMargins(0, 0, 0, 0)
        _edit_lay.setSpacing(6)

        self.btn_save = self._create_btn(
            "save", _("Kaydet"), lambda: self.save_clicked.emit(), variant="secondary"
        )
        _edit_lay.addWidget(self.btn_save)

        self.btn_save_as = self._create_btn(
            "save_as", _("Farklı Kaydet"), lambda: self.save_as_clicked.emit(), variant="secondary"
        )
        _edit_lay.addWidget(self.btn_save_as)

        self.btn_undo = self._create_btn(
            "undo", _("Geri Al"), lambda: self.undo_clicked.emit()
        )
        _edit_lay.addWidget(self.btn_undo)

        self.btn_redo = self._create_btn(
            "redo", _("İleri Al"), lambda: self.redo_clicked.emit()
        )
        _edit_lay.addWidget(self.btn_redo)

        self.btn_rotate_left = self._create_btn(
            "rotate_left", _("Sola Döndür"), lambda: self.rotate_left_clicked.emit()
        )
        _edit_lay.addWidget(self.btn_rotate_left)

        self.btn_rotate_right = self._create_btn(
            "rotate_right", _("Sağa Döndür"), lambda: self.rotate_right_clicked.emit()
        )
        _edit_lay.addWidget(self.btn_rotate_right)

        self._edit_buttons = [
            self.btn_save, self.btn_save_as, self.btn_undo,
            self.btn_redo, self.btn_rotate_left, self.btn_rotate_right,
        ]

        self.lay.addWidget(self._edit_container)
        self._edit_container.setVisible(False)  # İlk başta gizli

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

    # Düzenleme modu buton eşlemelerini uygular (view <-> edit)
    def _apply_edit_toolbar_state(self, is_editing: bool):
        """Düzenleme modu açıldığında toolbar butonlarını değiştirir."""
        # Sol bölüm: düzenleme modunda view butonlarını gizle, edit butonlarını göster
        if hasattr(self, "_edit_container"):
            self._edit_container.setVisible(is_editing)
        for b in self._view_left_buttons:
            b.setVisible(not is_editing)
        # Sağ bölüm: düzenleme modunda sil/döndür/filmstrip/özellik gizlenir
        self.btn_delete.setVisible(not is_editing)
        self.btn_rotate.setVisible(not is_editing)
        self.btn_filmstrip.setVisible(not is_editing)
        self.btn_info.setVisible(not is_editing)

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

    def set_fullscreen_state(self, fullscreen: bool):
        """Keeps the fullscreen button in sync with the host window's state.

        The window is the single source of truth for fullscreen, so every
        entry point (F11, toolbar, slideshow, Escape) funnels through it and
        the icon never drifts from the real state.
        """
        self._is_fullscreen = bool(fullscreen)
        self.btn_fullscreen.set_icon_name(
            "exit-fullscreen" if self._is_fullscreen else "maximize"
        )
        self.btn_fullscreen.setToolTip(
            _("Exit Fullscreen") if self._is_fullscreen else _("Fullscreen")
        )

    def retranslate_ui(self):
        self.btn_home.setToolTip(_("Home Screen"))
        self.btn_print.setToolTip(_("Print"))
        self.btn_share.setToolTip(_("Share"))
        self.btn_fullscreen.setToolTip(
            _("Exit Fullscreen") if self._is_fullscreen else _("Fullscreen")
        )
        self.btn_delete.setToolTip(_("Delete"))
        self.btn_rotate.setToolTip(_("Rotate"))
        self.btn_filmstrip.setToolTip(_("Filmstrip"))
        self.btn_edit.setToolTip(_("Edit"))
        self.btn_info.setToolTip(_("Özellikler"))
        # Düzenleme modu butonları
        self.btn_save.setToolTip(_("Kaydet"))
        self.btn_save_as.setToolTip(_("Farklı Kaydet"))
        self.btn_undo.setToolTip(_("Geri Al"))
        self.btn_redo.setToolTip(_("İleri Al"))
        self.btn_rotate_left.setToolTip(_("Sola Döndür"))
        self.btn_rotate_right.setToolTip(_("Sağa Döndür"))


__all__ = ["PhotosToolbar"]
