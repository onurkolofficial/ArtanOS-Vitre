# -*- coding: utf-8 -*-
"""
Vitre Photos - Floating GIF Animation Control Bar
Provides Play/Pause, speed adjustment (0.25x - 3.0x), timeline scrubber, and frame stepping.
Vitre UI bileşenleriyle yeniden yapılandırıldı.
"""

from typing import List
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import QHBoxLayout, QSlider, QMenu, QWidget, QLabel
from PySide6.QtGui import QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui import VitreCard, VitreButton, VitreLayout
from src.vitre_photos.core.constants import PHOTO_ACCENT, PHOTO_RADIUS_PILL


class GifToolbar(VitreCard):
    play_toggled = Signal()
    step_prev_clicked = Signal()
    step_next_clicked = Signal()
    frame_seek_requested = Signal(int)
    speed_changed = Signal(float)

    SPEEDS = [0.25, 0.5, 1.0, 1.5, 2.0, 3.0]

    def __init__(self, parent=None):
        super().__init__(
            parent=parent,
            hoverable=False,
            variant="default",
            radius=PHOTO_RADIUS_PILL,
            id="photosGifToolbar",
        )
        self.setFixedHeight(44)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()

    def _init_ui(self):
        self.lay = VitreLayout.horizontal(
            self, spacing=8, margins=(12, 0, 12, 0)
        )

        # 1. Play / Pause Button
        self.btn_play_pause = VitreButton(
            parent=self, variant="ghost", size="icon", id="gifBtnPlayPause"
        )
        self.btn_play_pause.setFixedSize(28, 28)
        self.btn_play_pause.setIcon(SvgIconHelper.icon("pause", "#ffffff", 16))
        self.btn_play_pause.setIconSize(QSize(16, 16))
        self.btn_play_pause.setToolTip(_("Pause Animation"))
        self.btn_play_pause.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_play_pause.clicked.connect(self.play_toggled.emit)
        self.lay.addWidget(self.btn_play_pause)

        # 2. Step Prev Frame
        self.btn_step_prev = VitreButton(
            parent=self, variant="ghost", size="icon", id="gifBtnStepPrev"
        )
        self.btn_step_prev.setFixedSize(26, 26)
        self.btn_step_prev.setIcon(SvgIconHelper.icon("arrow_left", "#94a3b8", 14))
        self.btn_step_prev.setIconSize(QSize(14, 14))
        self.btn_step_prev.setToolTip(_("Previous Frame"))
        self.btn_step_prev.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_step_prev.clicked.connect(self.step_prev_clicked.emit)
        self.lay.addWidget(self.btn_step_prev)

        # 3. Step Next Frame
        self.btn_step_next = VitreButton(
            parent=self, variant="ghost", size="icon", id="gifBtnStepNext"
        )
        self.btn_step_next.setFixedSize(26, 26)
        self.btn_step_next.setIcon(SvgIconHelper.icon("arrow_right", "#94a3b8", 14))
        self.btn_step_next.setIconSize(QSize(14, 14))
        self.btn_step_next.setToolTip(_("Next Frame"))
        self.btn_step_next.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_step_next.clicked.connect(self.step_next_clicked.emit)
        self.lay.addWidget(self.btn_step_next)

        # 4. Frame Scrubber Slider
        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setMinimum(0)
        self.slider.setMaximum(100)
        self.slider.setValue(0)
        self.slider.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.slider.sliderMoved.connect(self.frame_seek_requested.emit)
        self.lay.addWidget(self.slider, 1)

        # 5. Frame Counter Label
        self.lbl_frames = QLabel("0 / 0", self)
        self.lbl_frames.setStyleSheet(
            "color: #cbd5e1; font-size: 11px; font-weight: 600; min-width: 55px;"
        )
        self.lbl_frames.setAlignment(Qt.AlignCenter)
        self.lay.addWidget(self.lbl_frames)

        # 6. Playback Speed Selector
        self.btn_speed = VitreButton(
            parent=self, variant="secondary", size="sm", text="1.0x", id="gifBtnSpeed"
        )
        self.btn_speed.setFixedSize(54, 26)
        self.btn_speed.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_speed.setToolTip(_("Playback Speed:"))
        self._setup_speed_menu()
        self.lay.addWidget(self.btn_speed)

    def _setup_speed_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu {"
            "background: rgba(15, 23, 42, 0.95);"
            "border: 1px solid rgba(255, 255, 255, 0.12);"
            "border-radius: 8px;"
            "padding: 4px;"
            "}"
            "QMenu::item {"
            "color: #e2e8f0;"
            "padding: 6px 16px;"
            "border-radius: 4px;"
            "font-size: 12px;"
            "}"
            "QMenu::item:selected {"
            "background: rgba(255, 255, 255, 0.12);"
            "color: #ffffff;"
            "}"
        )
        for s in self.SPEEDS:
            text = f"{s}x"
            act = QAction(text, self)
            act.triggered.connect(lambda chk=False, sp=s: self._on_speed_selected(sp))
            menu.addAction(act)
        self.btn_speed.setMenu(menu)

    def _on_speed_selected(self, speed: float):
        self.btn_speed.setText(f"{speed}x")
        self.speed_changed.emit(speed)

    def set_playing_state(self, is_playing: bool):
        if is_playing:
            self.btn_play_pause.setIcon(SvgIconHelper.icon("pause", "#ffffff", 16))
            self.btn_play_pause.setToolTip(_("Pause Animation"))
        else:
            self.btn_play_pause.setIcon(SvgIconHelper.icon("play", "#ffffff", 16))
            self.btn_play_pause.setToolTip(_("Play Animation"))

    def update_frame(self, current: int, total: int):
        self.slider.blockSignals(True)
        self.slider.setMaximum(max(0, total - 1))
        self.slider.setValue(current)
        self.slider.blockSignals(False)

        self.lbl_frames.setText(f"{current + 1} / {total}")

    def retranslate_ui(self):
        self.btn_step_prev.setToolTip(_("Previous Frame"))
        self.btn_step_next.setToolTip(_("Next Frame"))
        self.btn_speed.setToolTip(_("Playback Speed:"))


__all__ = ["GifToolbar"]
