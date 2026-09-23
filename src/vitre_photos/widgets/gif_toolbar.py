# -*- coding: utf-8 -*-
"""
Vitre Photos - Floating GIF Animation Control Bar
Provides Play/Pause, speed adjustment (0.25x - 3.0x), timeline scrubber, and frame stepping.
"""

from typing import List
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QPushButton, QLabel, QSlider, QMenu, QWidget
)
from PySide6.QtGui import QAction

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class GifToolbar(QFrame):
    play_toggled = Signal()
    step_prev_clicked = Signal()
    step_next_clicked = Signal()
    frame_seek_requested = Signal(int)
    speed_changed = Signal(float)

    SPEEDS = [0.25, 0.5, 1.0, 1.5, 2.0, 3.0]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(44)
        self.setObjectName("gifToolbar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#gifToolbar {
                background: rgba(15, 23, 42, 0.90);
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 22px;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 14px;
                padding: 4px;
                color: #f1f5f9;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
            QPushButton:pressed {
                background: rgba(255, 255, 255, 0.20);
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #334155;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: rgba(255, 255, 255, 0.40);
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.6);
                width: 12px;
                margin-top: -4px;
                margin-bottom: -4px;
                border-radius: 6px;
            }
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(8)

        # 1. Play / Pause Button
        self.btn_play_pause = QPushButton(self)
        self.btn_play_pause.setFixedSize(28, 28)
        self.btn_play_pause.setIcon(SvgIconHelper.icon("pause", "#ffffff", 16))
        self.btn_play_pause.setIconSize(QSize(16, 16))
        self.btn_play_pause.setToolTip(_("Pause Animation"))
        self.btn_play_pause.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_play_pause.clicked.connect(self.play_toggled.emit)
        lay.addWidget(self.btn_play_pause)

        # 2. Step Prev Frame
        self.btn_step_prev = QPushButton(self)
        self.btn_step_prev.setFixedSize(26, 26)
        self.btn_step_prev.setIcon(SvgIconHelper.icon("arrow_left", "#94a3b8", 14))
        self.btn_step_prev.setIconSize(QSize(14, 14))
        self.btn_step_prev.setToolTip(_("Previous Frame"))
        self.btn_step_prev.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_step_prev.clicked.connect(self.step_prev_clicked.emit)
        lay.addWidget(self.btn_step_prev)

        # 3. Step Next Frame
        self.btn_step_next = QPushButton(self)
        self.btn_step_next.setFixedSize(26, 26)
        self.btn_step_next.setIcon(SvgIconHelper.icon("arrow_right", "#94a3b8", 14))
        self.btn_step_next.setIconSize(QSize(14, 14))
        self.btn_step_next.setToolTip(_("Next Frame"))
        self.btn_step_next.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_step_next.clicked.connect(self.step_next_clicked.emit)
        lay.addWidget(self.btn_step_next)

        # 4. Frame Scrubber Slider
        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setMinimum(0)
        self.slider.setMaximum(100)
        self.slider.setValue(0)
        self.slider.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.slider.sliderMoved.connect(self.frame_seek_requested.emit)
        lay.addWidget(self.slider, 1)

        # 5. Frame Counter Label
        self.lbl_frames = QLabel("0 / 0", self)
        self.lbl_frames.setStyleSheet("color: #cbd5e1; font-size: 11px; font-weight: 600; min-width: 55px;")
        self.lbl_frames.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_frames)

        # 6. Playback Speed Selector (Pill Button with menu)
        self.btn_speed = QPushButton("1.0x", self)
        self.btn_speed.setFixedSize(54, 26)
        self.btn_speed.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 13px;
                color: #f8fafc;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
            }
        """)
        self.btn_speed.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_speed.setToolTip(_("Playback Speed:"))
        self._setup_speed_menu()
        lay.addWidget(self.btn_speed)

    def _setup_speed_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: rgba(15, 23, 42, 0.95);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                color: #e2e8f0;
                padding: 6px 16px;
                border-radius: 4px;
                font-size: 12px;
            }
            QMenu::item:selected {
                background: rgba(255, 255, 255, 0.12);
                color: #ffffff;
            }
        """)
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
