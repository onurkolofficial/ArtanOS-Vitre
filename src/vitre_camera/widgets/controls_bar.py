# -*- coding: utf-8 -*-
"""
Vitre Camera - Bottom Controls Deck
Features Photo/Video mode switcher, animated Shutter/Record button,
recent media thumbnail preview, and camera folder quick launcher.
"""

from pathlib import Path
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame
)
from PySide6.QtGui import QCursor, QPixmap, QIcon, QPainter, QColor, QBrush, QPen

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper


class ShutterButton(QPushButton):
    """
    Modern circular shutter button.
    In Photo mode: White outer ring with smooth white inner circle.
    In Video mode: Red recording button with animated inner square when active.
    """
    def __init__(self, mode: str = "photo", parent=None):
        super().__init__(parent)
        self.mode = mode  # "photo" or "video"
        self.is_recording = False
        self.setFixedSize(70, 70)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet("background: transparent; border: none;")

        self._pulse_alpha = 1.0
        self._pulse_dir = -0.05
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(60)
        self._pulse_timer.timeout.connect(self._on_pulse)

    def set_mode(self, mode: str):
        self.mode = mode
        if mode == "photo":
            self.set_recording(False)
        self.update()

    def set_recording(self, recording: bool):
        self.is_recording = recording
        if recording:
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
            self._pulse_alpha = 1.0
        self.update()

    def _on_pulse(self):
        self._pulse_alpha += self._pulse_dir
        if self._pulse_alpha <= 0.4:
            self._pulse_alpha = 0.4
            self._pulse_dir = 0.05
        elif self._pulse_alpha >= 1.0:
            self._pulse_alpha = 1.0
            self._pulse_dir = -0.05
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        cx, cy = w / 2, w / 2

        if self.mode == "photo":
            # Outer white ring
            pen = QPen(QColor(255, 255, 255, 220), 4)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(4, 4, w - 8, w - 8)

            # Inner solid circle
            inner_r = (w - 18) / 2
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 245)))
            painter.drawEllipse(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2)

        else:  # "video" mode
            if not self.is_recording:
                # Idle video: Red outer ring + solid red inner circle
                pen = QPen(QColor(239, 68, 68, 220), 4)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(4, 4, w - 8, w - 8)

                inner_r = (w - 20) / 2
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(239, 68, 68, 245)))
                painter.drawEllipse(cx - inner_r, cy - inner_r, inner_r * 2, inner_r * 2)
            else:
                # Active recording: Pulsing red ring + inner stop square
                ring_color = QColor(239, 68, 68, int(self._pulse_alpha * 255))
                pen = QPen(ring_color, 4)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(4, 4, w - 8, w - 8)

                # Inner stop rounded square
                sq_size = 24
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(239, 68, 68, 255)))
                painter.drawRoundedRect(cx - sq_size / 2, cy - sq_size / 2, sq_size, sq_size, 6, 6)


class CameraControlsBar(QFrame):
    """Bottom control deck hosting mode toggle, shutter button, gallery thumbnail, and folders."""
    mode_changed = Signal(str)  # "photo" or "video"
    shutter_clicked = Signal()
    gallery_clicked = Signal(str)  # filepath
    open_folder_clicked = Signal()

    def __init__(self, config, controller, parent=None):
        super().__init__(parent)
        self.config = config
        self.controller = controller

        self.setObjectName("cameraControlsBar")
        self.setFixedHeight(120)
        self.setStyleSheet("""
            QFrame#cameraControlsBar {
                background: rgba(15, 23, 42, 0.75);
                border-top: 1px solid rgba(255, 255, 255, 0.08);
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 12)
        layout.setSpacing(6)

        # 1. Mode Switcher (PHOTO | VIDEO)
        mode_row = QHBoxLayout()
        mode_row.setAlignment(Qt.AlignCenter)
        mode_row.setSpacing(6)

        self.btn_mode_photo = QPushButton(_("Photo"))
        self.btn_mode_photo.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_mode_photo.setCheckable(True)

        self.btn_mode_video = QPushButton(_("Video"))
        self.btn_mode_video.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_mode_video.setCheckable(True)

        mode_style = """
            QPushButton {
                background: transparent;
                border: none;
                color: #94a3b8;
                font-size: 13px;
                font-weight: 700;
                padding: 4px 16px;
                border-radius: 14px;
            }
            QPushButton:hover {
                color: #f1f5f9;
            }
            QPushButton:checked {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """
        self.btn_mode_photo.setStyleSheet(mode_style)
        self.btn_mode_video.setStyleSheet(mode_style)

        if self.config.mode == "video":
            self.btn_mode_video.setChecked(True)
        else:
            self.btn_mode_photo.setChecked(True)

        self.btn_mode_photo.clicked.connect(lambda: self._set_mode("photo"))
        self.btn_mode_video.clicked.connect(lambda: self._set_mode("video"))

        mode_row.addWidget(self.btn_mode_photo)
        mode_row.addWidget(self.btn_mode_video)
        layout.addLayout(mode_row)

        # 2. Main Shutter Deck (Gallery Thumbnail | Shutter Button | Folder)
        deck_row = QHBoxLayout()
        deck_row.setContentsMargins(20, 0, 20, 0)

        # Left: Gallery Thumbnail Button
        self.btn_gallery = QPushButton()
        self.btn_gallery.setFixedSize(46, 46)
        self.btn_gallery.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_gallery.setToolTip(_("Open Recent Capture"))
        self.btn_gallery.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 2px solid rgba(255, 255, 255, 0.18);
                border-radius: 23px;
            }
            QPushButton:hover {
                border-color: #38bdf8;
                background: rgba(56, 189, 248, 0.15);
            }
        """)
        self.btn_gallery.clicked.connect(self._on_gallery_click)
        self._update_gallery_thumbnail()
        deck_row.addWidget(self.btn_gallery, 0, Qt.AlignLeft | Qt.AlignVCenter)

        deck_row.addStretch(1)

        # Center: Large Shutter / Record Button
        self.btn_shutter = ShutterButton(mode=self.config.mode, parent=self)
        self.btn_shutter.clicked.connect(self.shutter_clicked.emit)
        deck_row.addWidget(self.btn_shutter, 0, Qt.AlignCenter)

        deck_row.addStretch(1)

        # Right: Camera Storage Folder Button
        self.btn_folder = QPushButton()
        self.btn_folder.setFixedSize(46, 46)
        self.btn_folder.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_folder.setToolTip(_("Open Camera Folder"))
        self.btn_folder.setIcon(SvgIconHelper.icon("folder", "#f1f5f9", 20))
        self.btn_folder.setIconSize(QSize(20, 20))
        self.btn_folder.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 2px solid rgba(255, 255, 255, 0.18);
                border-radius: 23px;
            }
            QPushButton:hover {
                border-color: #38bdf8;
                background: rgba(56, 189, 248, 0.15);
            }
        """)
        self.btn_folder.clicked.connect(self.open_folder_clicked.emit)
        deck_row.addWidget(self.btn_folder, 0, Qt.AlignRight | Qt.AlignVCenter)

        layout.addLayout(deck_row)

        # Listen to capture events to update thumbnail
        self.controller.photo_captured.connect(self._on_new_media_captured)
        self.controller.video_stopped.connect(self._on_new_media_captured)

    def _set_mode(self, mode: str):
        self.config.mode = mode
        self.config.save()
        self.btn_mode_photo.setChecked(mode == "photo")
        self.btn_mode_video.setChecked(mode == "video")
        self.btn_shutter.set_mode(mode)
        self.mode_changed.emit(mode)

    def set_recording(self, recording: bool):
        self.btn_shutter.set_recording(recording)
        # Disable mode switching while recording
        self.btn_mode_photo.setEnabled(not recording)
        self.btn_mode_video.setEnabled(not recording)

    def _on_new_media_captured(self, file_path: str):
        self._update_gallery_thumbnail(file_path)

    def _update_gallery_thumbnail(self, specific_path: str = ""):
        target = None
        if specific_path and Path(specific_path).exists():
            target = Path(specific_path)
        else:
            # Find newest file in photo or video dir
            p_dir = Path(self.config.photo_dir)
            v_dir = Path(self.config.video_dir)
            all_files = []
            for d in (p_dir, v_dir):
                if d.exists():
                    all_files.extend([f for f in d.iterdir() if f.is_file()])
            if all_files:
                all_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
                target = all_files[0]

        if target and target.exists():
            self._current_thumbnail_path = str(target)
            if target.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                pix = QPixmap(str(target))
                if not pix.isNull():
                    scaled = pix.scaled(42, 42, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                    self.btn_gallery.setIcon(QIcon(scaled))
                    self.btn_gallery.setIconSize(QSize(42, 42))
                    return
            self.btn_gallery.setIcon(SvgIconHelper.icon("image", "#38bdf8", 20))
        else:
            self._current_thumbnail_path = ""
            self.btn_gallery.setIcon(SvgIconHelper.icon("image", "#94a3b8", 18))

    def _on_gallery_click(self):
        if getattr(self, "_current_thumbnail_path", ""):
            self.gallery_clicked.emit(self._current_thumbnail_path)
        else:
            self.open_folder_clicked.emit()
