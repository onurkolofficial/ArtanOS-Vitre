# -*- coding: utf-8 -*-
"""
Vitre Videos - Video View
Container hosting QVideoWidget, floating auto-hiding top & bottom control bars,
OSD feedback badges, and mouse activity detection.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, Signal, QTimer, QPoint
from PySide6.QtGui import QMouseEvent, QPixmap, QPainter, QColor, QFont, QImage, QCursor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSizePolicy, QGraphicsOpacityEffect, QStackedLayout
)
try:
    from PySide6.QtMultimediaWidgets import QVideoWidget
    HAS_VIDEO_WIDGET = True
except ImportError:
    QVideoWidget = None
    HAS_VIDEO_WIDGET = False

try:
    from PySide6.QtMultimedia import QVideoSink, QVideoFrame
    HAS_VIDEO_SINK = True
except ImportError:
    QVideoSink = None
    QVideoFrame = None
    HAS_VIDEO_SINK = False

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service

from .playback_bar import PlaybackBar


class VideoCanvasWidget(QWidget):
    """
    Direct QVideoSink frame rendering surface for platforms where
    PySide6.QtMultimediaWidgets is not installed (e.g. Debian/Ubuntu minimal).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sink = QVideoSink(self) if HAS_VIDEO_SINK else None
        if self.sink:
            self.sink.videoFrameChanged.connect(self._on_video_frame_changed)
        self._current_frame: Optional[QImage] = None
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setStyleSheet("background: #000000;")

    def _on_video_frame_changed(self, frame: QVideoFrame):
        if frame.isValid():
            self._current_frame = frame.toImage()
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)
        if self._current_frame and not self._current_frame.isNull():
            scaled = self._current_frame.scaled(
                self.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)


class _VideoOverlayTopBar(QFrame):
    """Top bar shown over video with home return, video title, and action toggles."""

    home_clicked = Signal()
    snapshot_clicked = Signal()
    playlist_toggled = Signal()
    info_toggled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(46)
        self.setObjectName("videoTopBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#videoTopBar {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(15, 23, 42, 0.85), stop:1 rgba(15, 23, 42, 0.0));
                border: none;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
            QLabel {
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
            }
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(8)

        # Back to Home
        self.btn_home = QPushButton(self)
        self.btn_home.setFixedSize(32, 32)
        self.btn_home.setIcon(SvgIconHelper.icon("home", "#ffffff", 16))
        self.btn_home.setToolTip(_("Back to Home"))
        self.btn_home.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_home.clicked.connect(self.home_clicked)
        lay.addWidget(self.btn_home)

        # Video Title
        self.lbl_title = QLabel("", self)
        self.lbl_title.setStyleSheet("color: #ffffff; font-weight: 600; font-size: 13px;")
        lay.addWidget(self.lbl_title, 1)

        # Snapshot button
        self.btn_snapshot = QPushButton(self)
        self.btn_snapshot.setFixedSize(32, 32)
        self.btn_snapshot.setIcon(SvgIconHelper.icon("camera-video" if "camera-video" in SvgIconHelper.SVGS else "image", "#cbd5e1", 16))
        self.btn_snapshot.setToolTip(_("Take Snapshot (S)"))
        self.btn_snapshot.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_snapshot.clicked.connect(self.snapshot_clicked)
        lay.addWidget(self.btn_snapshot)

        # Playlist Drawer
        self.btn_playlist = QPushButton(self)
        self.btn_playlist.setFixedSize(32, 32)
        self.btn_playlist.setIcon(SvgIconHelper.icon("film", "#cbd5e1", 16))
        self.btn_playlist.setToolTip(_("Playlist (P)"))
        self.btn_playlist.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_playlist.clicked.connect(self.playlist_toggled)
        lay.addWidget(self.btn_playlist)

        # Info Sidebar
        self.btn_info = QPushButton(self)
        self.btn_info.setFixedSize(32, 32)
        self.btn_info.setIcon(SvgIconHelper.icon("info", "#cbd5e1", 16))
        self.btn_info.setToolTip(_("Video Information (I)"))
        self.btn_info.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_info.clicked.connect(self.info_toggled)
        lay.addWidget(self.btn_info)

    def set_title(self, title: str):
        self.lbl_title.setText(title)


class _ErrorOverlayCard(QFrame):
    """Frosted warning card shown when a video file fails to decode or is corrupted."""
    open_file_clicked = Signal()
    home_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("videoErrorOverlay")
        self.setStyleSheet("""
            QFrame#videoErrorOverlay {
                background: rgba(15, 23, 42, 0.90);
                border: 1px solid rgba(239, 68, 68, 0.40);
                border-radius: 16px;
            }
            QLabel#errorTitle {
                color: #f87171;
                font-size: 18px;
                font-weight: 700;
            }
            QLabel#errorMsg {
                color: #cbd5e1;
                font-size: 13px;
                line-height: 1.4;
            }
            QLabel#errorDetail {
                color: #94a3b8;
                font-size: 11px;
                font-family: monospace;
            }
            QPushButton#errActionBtn {
                background: rgba(255, 255, 255, 0.10);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 8px 16px;
            }
            QPushButton#errActionBtn:hover {
                background: rgba(255, 255, 255, 0.18);
            }
            QPushButton#errActionPrimary {
                background: #ef4444;
                border: none;
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
                padding: 8px 18px;
            }
            QPushButton#errActionPrimary:hover {
                background: #dc2626;
            }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(12)
        lay.setAlignment(Qt.AlignCenter)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(SvgIconHelper.icon("info", "#ef4444", 48).pixmap(48, 48))
        icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(icon_lbl)

        self.lbl_title = QLabel(_("Video Could Not Be Played"))
        self.lbl_title.setObjectName("errorTitle")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_title)

        self.lbl_msg = QLabel(_("This video file is corrupted or in an unsupported format."))
        self.lbl_msg.setObjectName("errorMsg")
        self.lbl_msg.setAlignment(Qt.AlignCenter)
        self.lbl_msg.setWordWrap(True)
        lay.addWidget(self.lbl_msg)

        self.lbl_detail = QLabel("")
        self.lbl_detail.setObjectName("errorDetail")
        self.lbl_detail.setAlignment(Qt.AlignCenter)
        self.lbl_detail.setWordWrap(True)
        lay.addWidget(self.lbl_detail)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.setAlignment(Qt.AlignCenter)

        btn_home = QPushButton(_("Back to Home"))
        btn_home.setObjectName("errActionBtn")
        btn_home.setCursor(Qt.PointingHandCursor)
        btn_home.clicked.connect(self.home_clicked)
        btn_row.addWidget(btn_home)

        btn_open = QPushButton(_("Open Another Video"))
        btn_open.setObjectName("errActionPrimary")
        btn_open.setCursor(Qt.PointingHandCursor)
        btn_open.clicked.connect(self.open_file_clicked)
        btn_row.addWidget(btn_open)

        lay.addLayout(btn_row)

    def set_error(self, message: str, detail: str = ""):
        if message:
            self.lbl_msg.setText(message)
        if detail:
            self.lbl_detail.setText(detail)
            self.lbl_detail.setVisible(True)
        else:
            self.lbl_detail.setVisible(False)


class VideoView(QWidget):
    """Main video playback view with QVideoWidget and auto-hiding overlays."""

    fullscreen_requested = Signal()
    home_requested = Signal()
    open_file_requested = Signal()
    snapshot_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setStyleSheet("background: #000000;")

        # Auto-hide overlay controls timer
        self._hide_timer = QTimer(self)
        self._hide_timer.setInterval(3000)
        self._hide_timer.timeout.connect(self._on_hide_timeout)
        self._controls_visible = True
        self._is_playing = False
        self._has_error = False

        self._init_ui()

    def _init_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. Overlay Top Bar
        self.top_bar = _VideoOverlayTopBar(self)
        self.top_bar.home_clicked.connect(self.home_requested)
        self.top_bar.snapshot_clicked.connect(self.snapshot_requested)
        root_lay.addWidget(self.top_bar)

        # 2. Video Surface in center with stacked layout for error overlay
        self.video_container = QWidget(self)
        self.video_container.setStyleSheet("background: #000000;")
        self.container_stack = QStackedLayout(self.video_container)
        self.container_stack.setStackingMode(QStackedLayout.StackingMode.StackAll)

        if HAS_VIDEO_WIDGET and QVideoWidget is not None:
            self.video_widget = QVideoWidget(self.video_container)
            self.video_output = self.video_widget
        else:
            self.video_widget = VideoCanvasWidget(self.video_container)
            self.video_output = self.video_widget.sink
        self.video_widget.setStyleSheet("background: #000000;")
        self.video_widget.setMouseTracking(True)
        self.video_widget.installEventFilter(self)
        self.container_stack.addWidget(self.video_widget)

        # Error Overlay Card (stacked on top of video surface)
        self.error_overlay_wrap = QWidget(self.video_container)
        self.error_overlay_wrap.setAttribute(Qt.WA_TranslucentBackground, True)
        err_center_lay = QVBoxLayout(self.error_overlay_wrap)
        err_center_lay.setAlignment(Qt.AlignCenter)
        self.error_card = _ErrorOverlayCard(self.error_overlay_wrap)
        self.error_card.home_clicked.connect(self.home_requested)
        self.error_card.open_file_clicked.connect(self.open_file_requested)
        err_center_lay.addWidget(self.error_card)
        self.error_overlay_wrap.setVisible(False)
        self.container_stack.addWidget(self.error_overlay_wrap)

        root_lay.addWidget(self.video_container, 1)

        # 3. Bottom Playback Control Bar
        self.playback_bar = PlaybackBar(self)
        root_lay.addWidget(self.playback_bar)

        # Connect top bar buttons to playback bar signals
        self.top_bar.playlist_toggled.connect(self.playback_bar.playlist_toggled)
        self.top_bar.info_toggled.connect(self.playback_bar.info_toggled)

    def show_error(self, message: str, detail: str = ""):
        self._has_error = True
        self.error_card.set_error(message, detail)
        self.error_overlay_wrap.setVisible(True)
        self._show_controls()

    def clear_error(self):
        self._has_error = False
        self.error_overlay_wrap.setVisible(False)

    def set_playing_state(self, is_playing: bool):
        self._is_playing = is_playing
        self.playback_bar.set_playing_state(is_playing)
        if is_playing:
            self.clear_error()
            self._start_hide_timer()
        else:
            self._show_controls()

    def set_title(self, title: str):
        self.top_bar.set_title(title)

    # -------------------------------------------------------------
    # Auto-hide Controls Logic
    # -------------------------------------------------------------

    def mouseMoveEvent(self, e: QMouseEvent):
        super().mouseMoveEvent(e)
        self._show_controls()
        if self._is_playing:
            self._start_hide_timer()

    def _start_hide_timer(self):
        self._hide_timer.stop()
        self._hide_timer.start(3000)

    def _show_controls(self):
        self._hide_timer.stop()
        if not self._controls_visible:
            self._controls_visible = True
            self.top_bar.setVisible(True)
            self.playback_bar.setVisible(True)
            self.unsetCursor()

    def _on_hide_timeout(self):
        if self._is_playing and self._controls_visible:
            # Check if mouse is over playback bar or top bar
            cursor_pos = self.mapFromGlobal(QCursor.pos())
            if not self.playback_bar.geometry().contains(cursor_pos) and not self.top_bar.geometry().contains(cursor_pos):
                self._controls_visible = False
                self.top_bar.setVisible(False)
                self.playback_bar.setVisible(False)
                self.setCursor(Qt.BlankCursor)

    def eventFilter(self, watched, event):
        if watched == self.video_widget:
            if event.type() == QMouseEvent.MouseMove:
                self.mouseMoveEvent(event)
            elif event.type() == QMouseEvent.MouseButtonDblClick:
                if event.button() == Qt.LeftButton:
                    self.fullscreen_requested.emit()
                    return True
            elif event.type() == QMouseEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    self.playback_bar.play_toggled.emit()
                    return True
        return super().eventFilter(watched, event)
