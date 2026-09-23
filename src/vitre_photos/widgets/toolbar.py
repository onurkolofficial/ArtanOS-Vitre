# -*- coding: utf-8 -*-
"""
Vitre Photos Floating Acrylic Toolbar
Provides viewing, navigation, zoom, transformation, and edit toggles.
"""

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QPushButton, QLabel, QSlider, QWidget
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class PhotosToolbar(QFrame):
    home_clicked = Signal()
    zoom_in_clicked = Signal()
    zoom_out_clicked = Signal()
    zoom_fit_clicked = Signal()
    zoom_100_clicked = Signal()
    rotate_left_clicked = Signal()
    rotate_right_clicked = Signal()
    flip_h_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    slideshow_clicked = Signal()
    fullscreen_clicked = Signal()
    edit_toggled = Signal(bool)
    info_toggled = Signal()
    filmstrip_toggled = Signal()
    undo_clicked = Signal()
    redo_clicked = Signal()
    save_clicked = Signal()
    save_as_clicked = Signal()
    delete_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(48)
        self.setObjectName("photosToolbar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#photosToolbar {
                background: rgba(15, 23, 42, 0.82);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.10);
            }
            QPushButton:pressed {
                background: rgba(56, 189, 248, 0.25);
            }
            QPushButton:disabled {
                opacity: 0.3;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
                font-weight: 500;
            }
        """)

        self.is_edit_mode = False
        self._init_ui()

    def _init_ui(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(6)

        # 0. Home Button
        self.btn_home = self._create_btn("home", _("Home Screen"), self.home_clicked)
        lay.addWidget(self.btn_home)
        lay.addWidget(self._create_separator())

        # 1. Left: Navigation & Counter
        self.btn_prev = self._create_btn("arrow_left", _("Previous Image (Left Arrow)"), self.prev_clicked)
        self.btn_next = self._create_btn("arrow_right", _("Next Image (Right Arrow)"), self.next_clicked)
        lay.addWidget(self.btn_prev)
        lay.addWidget(self.btn_next)

        self.lbl_counter = QLabel("0 / 0", self)
        self.lbl_counter.setStyleSheet("color: #94a3b8; font-weight: 600; padding: 0 4px;")
        lay.addWidget(self.lbl_counter)

        lay.addWidget(self._create_separator())

        # 2. Center-Left: Zoom controls
        self.btn_zoom_out = self._create_btn("minus" if "minus" in SvgIconHelper.SVGS else "zoom_out", _("Zoom Out (Ctrl+-)"), self.zoom_out_clicked)
        self.lbl_zoom = QLabel("100%", self)
        self.lbl_zoom.setFixedWidth(44)
        self.lbl_zoom.setAlignment(Qt.AlignCenter)
        self.lbl_zoom.setStyleSheet("color: #f8fafc; font-weight: 600;")
        self.btn_zoom_in = self._create_btn("plus", _("Zoom In (Ctrl++)"), self.zoom_in_clicked)
        self.btn_zoom_fit = self._create_btn("fullscreen", _("Fit to Window (Ctrl+0)"), self.zoom_fit_clicked)
        self.btn_zoom_100 = self._create_btn("icon_size", _("Actual Size 1:1 (Ctrl+1)"), self.zoom_100_clicked)

        lay.addWidget(self.btn_zoom_out)
        lay.addWidget(self.lbl_zoom)
        lay.addWidget(self.btn_zoom_in)
        lay.addWidget(self.btn_zoom_fit)
        lay.addWidget(self.btn_zoom_100)

        lay.addWidget(self._create_separator())

        # 3. Transform & Viewing
        self.btn_rot_left = self._create_btn("refresh", _("Rotate Left 90° (Ctrl+L)"), self.rotate_left_clicked)
        self.btn_rot_right = self._create_btn("refresh", _("Rotate Right 90° (Ctrl+R)"), self.rotate_right_clicked)
        self.btn_rotate_left = self.btn_rot_left
        self.btn_rotate_right = self.btn_rot_right
        self.btn_flip_h = self._create_btn("split_vertical", _("Flip Horizontal"), self.flip_h_clicked)
        self.btn_slideshow = self._create_btn("play", _("Start Slideshow (F5)"), self.slideshow_clicked)

        lay.addWidget(self.btn_rot_left)
        lay.addWidget(self.btn_rot_right)
        lay.addWidget(self.btn_flip_h)
        lay.addWidget(self.btn_slideshow)

        lay.addStretch(1)

        # 4. Right: Edit mode, Undo, Redo, Save, Info, Filmstrip
        self.btn_undo = self._create_btn("arrow_left", _("Undo (Ctrl+Z)"), self.undo_clicked)
        self.btn_undo.setEnabled(False)
        self.btn_redo = self._create_btn("arrow_right", _("Redo (Ctrl+Y)"), self.redo_clicked)
        self.btn_redo.setEnabled(False)
        lay.addWidget(self.btn_undo)
        lay.addWidget(self.btn_redo)

        lay.addWidget(self._create_separator())

        self.btn_save = self._create_btn("check", _("Save Changes (Ctrl+S)"), self.save_clicked)
        self.btn_save.setStyleSheet("QPushButton { background: rgba(16, 185, 129, 0.2); border: 1px solid rgba(16, 185, 129, 0.4); border-radius: 6px; } QPushButton:hover { background: rgba(16, 185, 129, 0.35); }")
        lay.addWidget(self.btn_save)

        self.btn_filmstrip = self._create_btn("grid", _("Toggle Filmstrip (F)"), self.filmstrip_toggled)
        lay.addWidget(self.btn_filmstrip)

        self.btn_info = self._create_btn("info", _("Image Details (I)"), self.info_toggled)
        lay.addWidget(self.btn_info)

        # Edit button
        self.btn_edit = QPushButton(_("Edit"), self)
        self.btn_edit.setFixedHeight(30)
        self.btn_edit.setIcon(SvgIconHelper.icon("sliders", "#ffffff", 14))
        self.btn_edit.setIconSize(QSize(14, 14))
        self.btn_edit.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_edit.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                padding: 0 12px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                border-color: rgba(255, 255, 255, 0.22);
            }
        """)
        self.btn_edit.clicked.connect(self._toggle_edit_mode)
        lay.addWidget(self.btn_edit)

        # Delete
        self.btn_delete = self._create_btn("trash", _("Delete Image (Del)"), self.delete_clicked)
        self.btn_delete.setStyleSheet("QPushButton:hover { background: rgba(239, 68, 68, 0.25); }")
        lay.addWidget(self.btn_delete)

    def _create_btn(self, icon_name: str, tip: str, callback) -> QPushButton:
        btn = QPushButton(self)
        btn.setFixedSize(30, 30)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#e2e8f0", 16))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tip)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.clicked.connect(callback)
        return btn

    def _create_separator(self) -> QFrame:
        sep = QFrame(self)
        sep.setFrameShape(QFrame.VLine)
        sep.setFrameShadow(QFrame.Plain)
        sep.setFixedHeight(18)
        sep.setStyleSheet("color: rgba(255, 255, 255, 0.12);")
        return sep

    def _toggle_edit_mode(self):
        self.is_edit_mode = not self.is_edit_mode
        if self.is_edit_mode:
            self.btn_edit.setText(_("Done"))
            self.btn_edit.setStyleSheet("""
                QPushButton {
                    background: rgba(16, 185, 129, 0.25);
                    border: 1px solid rgba(16, 185, 129, 0.45);
                    color: #ffffff;
                    font-weight: 600;
                    padding: 0 12px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background: rgba(16, 185, 129, 0.38);
                }
            """)
        else:
            self.btn_edit.setText(_("Edit"))
            self.btn_edit.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    color: #ffffff;
                    font-weight: 600;
                    padding: 0 12px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.14);
                    border-color: rgba(255, 255, 255, 0.22);
                }
            """)
        self.edit_toggled.emit(self.is_edit_mode)

    def update_zoom_display(self, zoom: float):
        pct = int(round(zoom * 100))
        self.lbl_zoom.setText(f"{pct}%")

    def update_counter(self, current: int, total: int):
        if total > 0:
            self.lbl_counter.setText(f"{current + 1} / {total}")
        else:
            self.lbl_counter.setText("0 / 0")

    def update_history_state(self, can_undo: bool, can_redo: bool):
        self.btn_undo.setEnabled(can_undo)
        self.btn_redo.setEnabled(can_redo)

    def retranslate_ui(self):
        self.btn_home.setToolTip(_("Home Screen"))
        self.btn_prev.setToolTip(_("Previous Image (Left Arrow)"))
        self.btn_next.setToolTip(_("Next Image (Right Arrow)"))
        self.btn_zoom_out.setToolTip(_("Zoom Out (Ctrl+-)"))
        self.btn_zoom_in.setToolTip(_("Zoom In (Ctrl++)"))
        self.btn_zoom_fit.setToolTip(_("Fit to Window (Ctrl+0)"))
        self.btn_zoom_100.setToolTip(_("Actual Size 1:1 (Ctrl+1)"))
        self.btn_rotate_left.setToolTip(_("Rotate Left 90° (Ctrl+L)"))
        self.btn_rotate_right.setToolTip(_("Rotate Right 90° (Ctrl+R)"))
        self.btn_slideshow.setToolTip(_("Start Slideshow (F5)"))
        self.btn_save.setToolTip(_("Save Changes (Ctrl+S)"))
        self.btn_filmstrip.setToolTip(_("Toggle Filmstrip (F)"))
        self.btn_info.setToolTip(_("Image Details (I)"))
        self.btn_delete.setToolTip(_("Delete Image (Del)"))
        self.btn_edit.setText(_("Done") if self.is_edit_mode else _("Edit"))

