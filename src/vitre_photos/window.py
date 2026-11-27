# -*- coding: utf-8 -*-
"""
Vitre Photos - Main Window
Standalone top-level window for Vitre Photos, built on VitreWindow
(frameless, acrylic frosted glass, integrated VitreHeaderBar).
"""

import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QKeySequence, QShortcut

from src.vitre_shell.core.i18n import _
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service, install_global_cursor_filter
from src.vitre_ui import VitreWindow
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_photos.core.content_widget import PhotosContentWidget, create_photos_widget
from src.vitre_photos.views.canvas import PhotoCanvas

logger = logging.getLogger("VitrePhotos.Window")


class VitrePhotosWindow(VitreWindow, VitreElementMixin):
    """
    Standalone window housing the PhotosContentWidget.
    Uses VitreWindow for native frameless acrylic window handling
    with an integrated VitreHeaderBar.
    """

    def __init__(
        self,
        initial_path: Optional[Path] = None,
        parent=None,
    ):
        super().__init__(
            title=_("Photos"),
            app_id="vitre-photos",
            icon="image",
            width=1120,
            height=720,
            min_width=850,
            min_height=560,
            parent=parent,
            id="vitrePhotosWindow",
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        self._is_maximized = False
        self._normal_geometry = QRect()

        self._init_ui(initial_path)
        self._setup_shortcuts()
        self.init_frosted_glass()

    def _init_ui(self, initial_path: Optional[Path]):
        self.content_widget = PhotosContentWidget(
            initial_path=initial_path, parent=self
        )
        self.content_widget.title_changed.connect(self._on_title_changed)
        self.content_widget.title_changed.connect(
            lambda app_title, file_name: self.header_bar.set_subtitle(file_name)
        )
        self.set_content_widget(self.content_widget)

    def _setup_shortcuts(self):
        cw = self.content_widget
        QShortcut(QKeySequence("Ctrl+O"), self, cw.prompt_open_file)
        QShortcut(QKeySequence(Qt.Key_Left), self, cw.service.prev_image)
        QShortcut(QKeySequence(Qt.Key_Right), self, cw.service.next_image)
        QShortcut(QKeySequence("Ctrl+="), self, cw.canvas.zoom_in)
        QShortcut(QKeySequence("Ctrl++"), self, cw.canvas.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self, cw.canvas.zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self, cw.canvas.zoom_to_fit)
        QShortcut(QKeySequence("Ctrl+1"), self, cw.canvas.zoom_100)
        QShortcut(QKeySequence("Ctrl+L"), self, lambda: cw.service.rotate_90(clockwise=False))
        QShortcut(QKeySequence("Ctrl+R"), self, lambda: cw.service.rotate_90(clockwise=True))
        QShortcut(QKeySequence("Ctrl+S"), self, cw._on_save_clicked)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, cw._on_save_as_clicked)
        QShortcut(QKeySequence("Ctrl+Z"), self, cw.service.undo)
        QShortcut(QKeySequence("Ctrl+Y"), self, cw.service.redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, cw.service.redo)
        QShortcut(QKeySequence("F5"), self, cw._toggle_slideshow)
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key_F), self, cw._on_filmstrip_toggled)
        QShortcut(QKeySequence(Qt.Key_I), self, cw._on_info_toggled)
        QShortcut(QKeySequence(Qt.Key_E), self, cw.toolbar._toggle_edit_mode)
        QShortcut(QKeySequence(Qt.Key_Delete), self, cw._on_delete_clicked)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self._on_escape_pressed)
        QShortcut(QKeySequence(Qt.Key_Space), self, cw.service.gif_player.toggle)

    def _on_title_changed(self, app_title: str, file_name: str):
        if file_name:
            self.setWindowTitle(f"{file_name} - {app_title} - ArtanOS")
        else:
            self.setWindowTitle(f"{app_title} - ArtanOS")

    # ------------------------------------------------------------------
    # Delegate pass-through properties & methods for backward compatibility
    # ------------------------------------------------------------------
    @property
    def current_path(self) -> Optional[Path]:
        return self.content_widget.current_path

    @property
    def is_slideshow_active(self) -> bool:
        return self.content_widget.is_slideshow_active

    @property
    def engine(self):
        return self.content_widget.service.engine

    @property
    def loader(self):
        return self.content_widget.service.loader

    @property
    def canvas(self):
        return self.content_widget.canvas

    @property
    def toolbar(self):
        return self.content_widget.toolbar

    @property
    def edit_sidebar(self):
        return self.content_widget.edit_sidebar

    @property
    def info_sidebar(self):
        return self.content_widget.info_sidebar

    @property
    def filmstrip(self):
        return self.content_widget.filmstrip

    @property
    def home_view(self):
        return self.content_widget.home_view

    @property
    def gif_player(self):
        return self.content_widget.service.gif_player

    @property
    def service(self):
        return self.content_widget.service

    def open_path(self, path: Path):
        self.content_widget.open_path(path)

    def show_home(self):
        self.content_widget.show_home()

    def start_slideshow(self):
        self.content_widget.start_slideshow()

    def stop_slideshow(self):
        self.content_widget.stop_slideshow()

    def toggle_info_sidebar(self):
        self.content_widget.toggle_info_sidebar()

    def prompt_open_file(self):
        self.content_widget.prompt_open_file()

    def prompt_open_folder(self):
        self.content_widget.prompt_open_folder()

    def toggle_edit_sidebar(self):
        self.content_widget.toggle_edit_sidebar()

    def retranslate_ui(self):
        self.setWindowTitle(_("Photos") + " - ArtanOS")
        self.content_widget.retranslate_ui()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            enable_window_blur(self, "vitre-photos")
        except Exception:
            pass

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self.update()

    def _on_escape_pressed(self):
        if self.content_widget._is_slideshow:
            self.content_widget.stop_slideshow()
        elif self.isFullScreen():
            self._toggle_fullscreen()
        elif self.content_widget.canvas._mode == PhotoCanvas.MODE_CROP:
            self.content_widget._on_cancel_crop()

    def dragEnterEvent(self, e):
        self.content_widget.dragEnterEvent(e)

    def dropEvent(self, e):
        self.content_widget.dropEvent(e)


__all__ = ["VitrePhotosWindow", "create_photos_widget"]
