# -*- coding: utf-8 -*-
"""
Vitre Videos - Playback Control Bar
Frosted-glass floating control bar with seek progress, transport controls,
volume, speed, loop mode, and fullscreen toggles.
"""

from typing import Optional

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
    QSlider, QMenu, QWidget, QSizePolicy
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


def _format_time(ms: int) -> str:
    total_seconds = max(0, int(ms // 1000))
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


class PlaybackBar(QFrame):
    """Floating acrylic playback controls at the bottom of the video view."""

    play_toggled = Signal()
    seek_requested = Signal(int)           # ms
    prev_clicked = Signal()
    next_clicked = Signal()
    step_backward_clicked = Signal()       # -10s
    step_forward_clicked = Signal()        # +10s
    volume_changed = Signal(int)           # 0 - 100
    mute_toggled = Signal()
    speed_changed = Signal(float)          # 1.0, 1.5, etc.
    loop_mode_toggled = Signal()
    playlist_toggled = Signal()
    info_toggled = Signal()
    fullscreen_toggled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("playbackBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedHeight(84)

        self._is_seeking = False
        self._duration_ms = 0
        self._position_ms = 0
        self._is_playing = False
        self._loop_mode = 0  # 0=Off, 1=One, 2=All

        self._init_ui()
        self._apply_styling()

    def _init_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(16, 8, 16, 10)
        root_lay.setSpacing(4)

        # -------------------------------------------------------------
        # Row 1: Seek Progress Slider
        # -------------------------------------------------------------
        self.seek_slider = QSlider(Qt.Horizontal, self)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.setValue(0)
        self.seek_slider.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.seek_slider.sliderPressed.connect(self._on_slider_pressed)
        self.seek_slider.sliderMoved.connect(self._on_slider_moved)
        self.seek_slider.sliderReleased.connect(self._on_slider_released)
        root_lay.addWidget(self.seek_slider)

        # -------------------------------------------------------------
        # Row 2: Transport & Secondary Controls
        # -------------------------------------------------------------
        ctrl_row = QHBoxLayout()
        ctrl_row.setContentsMargins(0, 0, 0, 0)
        ctrl_row.setSpacing(6)

        # Time label: 00:00:00 / 00:00:00
        self.lbl_time = QLabel("00:00 / 00:00", self)
        self.lbl_time.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 500; min-width: 100px;")
        ctrl_row.addWidget(self.lbl_time)

        ctrl_row.addSpacing(8)

        # Left / Center Controls: Prev, -10s, Play/Pause, +10s, Next
        self.btn_prev = self._create_btn("arrow_left", _("Previous Video"), self.prev_clicked, size=32)
        ctrl_row.addWidget(self.btn_prev)

        self.btn_step_back = self._create_btn("backward" if "backward" in SvgIconHelper.SVGS else "arrow_left", _("Rewind 10s (Left Arrow)"), self.step_backward_clicked, size=32)
        ctrl_row.addWidget(self.btn_step_back)

        # Primary Play/Pause Button
        self.btn_play = QPushButton(self)
        self.btn_play.setFixedSize(38, 38)
        self.btn_play.setIcon(SvgIconHelper.icon("play", "#0f172a", 18))
        self.btn_play.setIconSize(QSize(18, 18))
        self.btn_play.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_play.setStyleSheet("""
            QPushButton {
                background: #ffffff;
                border-radius: 19px;
                border: none;
            }
            QPushButton:hover {
                background: #f1f5f9;
            }
            QPushButton:pressed {
                background: #cbd5e1;
            }
        """)
        self.btn_play.clicked.connect(self.play_toggled)
        ctrl_row.addWidget(self.btn_play)

        self.btn_step_fwd = self._create_btn("forward" if "forward" in SvgIconHelper.SVGS else "arrow_right", _("Forward 10s (Right Arrow)"), self.step_forward_clicked, size=32)
        ctrl_row.addWidget(self.btn_step_fwd)

        self.btn_next = self._create_btn("arrow_right", _("Next Video"), self.next_clicked, size=32)
        ctrl_row.addWidget(self.btn_next)

        # Spacer to push secondary controls right
        ctrl_row.addStretch(1)

        # Volume Controls
        self.btn_mute = self._create_btn("volume_high", _("Mute / Unmute (M)"), self.mute_toggled, size=32)
        ctrl_row.addWidget(self.btn_mute)

        self.volume_slider = QSlider(Qt.Horizontal, self)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(80)
        self.volume_slider.setFixedWidth(80)
        self.volume_slider.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.volume_slider.valueChanged.connect(self.volume_changed)
        ctrl_row.addWidget(self.volume_slider)

        ctrl_row.addSpacing(10)

        # Playback Speed Button (Menu)
        self.btn_speed = QPushButton("1.0x", self)
        self.btn_speed.setFixedHeight(28)
        self.btn_speed.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_speed.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #e2e8f0;
                font-size: 11px;
                font-weight: 600;
                padding: 0 8px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
                color: #ffffff;
            }
        """)
        self._setup_speed_menu()
        ctrl_row.addWidget(self.btn_speed)

        # Loop mode button
        self.btn_loop = self._create_btn("repeat" if "repeat" in SvgIconHelper.SVGS else "refresh", _("Repeat Mode"), self.loop_mode_toggled, size=32)
        ctrl_row.addWidget(self.btn_loop)

        # Playlist sidebar toggle
        self.btn_playlist = self._create_btn("film", _("Playlist"), self.playlist_toggled, size=32)
        ctrl_row.addWidget(self.btn_playlist)

        # Info toggle
        self.btn_info = self._create_btn("info", _("Video Details (I)"), self.info_toggled, size=32)
        ctrl_row.addWidget(self.btn_info)

        # Fullscreen toggle
        self.btn_fullscreen = self._create_btn("fullscreen", _("Toggle Fullscreen (F11)"), self.fullscreen_toggled, size=32)
        ctrl_row.addWidget(self.btn_fullscreen)

        root_lay.addLayout(ctrl_row)

    def _create_btn(self, icon_name: str, tooltip: str, callback, size: int = 32) -> QPushButton:
        btn = QPushButton(self)
        btn.setFixedSize(size, size)
        btn.setIcon(SvgIconHelper.icon(icon_name, "#cbd5e1", 16))
        btn.setIconSize(QSize(16, 16))
        btn.setToolTip(tooltip)
        btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
            QPushButton:pressed {
                background: rgba(255, 255, 255, 0.20);
            }
        """)
        btn.clicked.connect(callback)
        return btn

    def _setup_speed_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #1e293b;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 4px;
                color: #f8fafc;
            }
            QMenu::item {
                padding: 6px 18px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background: rgba(255, 255, 255, 0.12);
            }
        """)
        for spd in [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0]:
            act = menu.addAction(f"{spd}x")
            act.triggered.connect(lambda checked=False, s=spd: self._set_speed(s))
        self.btn_speed.setMenu(menu)

    def _set_speed(self, speed: float):
        self.btn_speed.setText(f"{speed}x")
        self.speed_changed.emit(speed)

    def _apply_styling(self):
        self.setStyleSheet("""
            QFrame#playbackBar {
                background: rgba(15, 23, 42, 0.88);
                border-top: 1px solid rgba(255, 255, 255, 0.10);
            }
            /* Seek Slider */
            QSlider::groove:horizontal {
                height: 4px;
                background: rgba(255, 255, 255, 0.20);
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #ffffff;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
                background: #ffffff;
            }
            QSlider::handle:horizontal:hover {
                background: #f1f5f9;
                box-shadow: 0 0 6px rgba(255, 255, 255, 0.8);
            }
        """)

    # -------------------------------------------------------------
    # State Synchronization
    # -------------------------------------------------------------

    def set_playing_state(self, is_playing: bool):
        self._is_playing = is_playing
        icon_name = "pause" if is_playing else "play"
        self.btn_play.setIcon(SvgIconHelper.icon(icon_name, "#0f172a", 18))
        self.btn_play.setToolTip(_("Pause (Space)") if is_playing else _("Play (Space)"))

    def update_position(self, pos_ms: int):
        self._position_ms = pos_ms
        if not self._is_seeking and self._duration_ms > 0:
            val = int((pos_ms / self._duration_ms) * 1000)
            self.seek_slider.setValue(val)
        self._update_time_label()

    def update_duration(self, dur_ms: int):
        self._duration_ms = dur_ms
        self._update_time_label()

    def _update_time_label(self):
        pos_str = _format_time(self._position_ms)
        dur_str = _format_time(self._duration_ms)
        self.lbl_time.setText(f"{pos_str} / {dur_str}")

    def update_volume(self, volume_percent: int, is_muted: bool):
        self.volume_slider.blockSignals(True)
        self.volume_slider.setValue(volume_percent)
        self.volume_slider.blockSignals(False)

        if is_muted or volume_percent == 0:
            icon_name = "volume_mute"
        elif volume_percent < 45:
            icon_name = "volume_low"
        else:
            icon_name = "volume_high"
        self.btn_mute.setIcon(SvgIconHelper.icon(icon_name, "#cbd5e1", 16))

    def update_loop_mode(self, mode: int):
        self._loop_mode = mode
        if mode == 1:
            self.btn_loop.setStyleSheet("QPushButton { background: rgba(255, 255, 255, 0.25); border-radius: 6px; }")
            self.btn_loop.setToolTip(_("Repeat One"))
        elif mode == 2:
            self.btn_loop.setStyleSheet("QPushButton { background: rgba(255, 255, 255, 0.15); border-radius: 6px; }")
            self.btn_loop.setToolTip(_("Repeat All"))
        else:
            self.btn_loop.setStyleSheet("QPushButton { background: transparent; border-radius: 6px; }")
            self.btn_loop.setToolTip(_("Repeat Off"))

    # -------------------------------------------------------------
    # Seek Slider Events
    # -------------------------------------------------------------

    def _on_slider_pressed(self):
        self._is_seeking = True

    def _on_slider_moved(self, val: int):
        if self._duration_ms > 0:
            target_ms = int((val / 1000.0) * self._duration_ms)
            self._position_ms = target_ms
            self._update_time_label()

    def _on_slider_released(self):
        self._is_seeking = False
        val = self.seek_slider.value()
        if self._duration_ms > 0:
            target_ms = int((val / 1000.0) * self._duration_ms)
            self.seek_requested.emit(target_ms)
