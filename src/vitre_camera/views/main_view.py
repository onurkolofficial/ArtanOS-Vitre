# -*- coding: utf-8 -*-
"""
Vitre Camera - Main View (CameraMainView / VitreCameraContentWidget)
Integrates TopBar, Live Viewfinder with HUD overlays, and Bottom Controls Deck
with countdown timer management, shutter execution, and settings modal.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QTimer, QUrl, QPoint
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QCursor, QDesktopServices

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreLayout
from src.vitre_camera.core.models import CameraConfig
from src.vitre_camera.core.constants import DEFAULT_WIDTH, DEFAULT_HEIGHT
from src.vitre_camera.controllers.camera_controller import CameraController
from src.vitre_camera.layouts.viewfinder import CameraViewfinder
from src.vitre_camera.layouts.top_bar import CameraTopBar
from src.vitre_camera.layouts.controls_bar import CameraControlsBar
from src.vitre_camera.dialogs.settings_dialog import CameraSettingsDialog


class CameraMainView(QWidget):
    """
    Core camera suite primary view.
    Can run embedded inside the Vitre Window Manager container or
    standalone within VitreCameraWindow.
    """
    DEFAULT_WIDTH = DEFAULT_WIDTH
    DEFAULT_HEIGHT = DEFAULT_HEIGHT

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("cameraContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        self.config = CameraConfig()
        self.controller = CameraController(self.config, self)

        # Countdown timer state
        self._countdown_remaining: int = 0
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._on_countdown_tick)

        self._init_ui()
        self._connect_signals()

        # Connect language change updates
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root_layout = VitreLayout.vertical(self, spacing=0, margins=0)

        # 1. Top Navigation Bar
        self.top_bar = CameraTopBar(self.config, self.controller, self)
        root_layout.addWidget(self.top_bar)

        # 2. Main Viewfinder Container (with camera video, overlays, grid, countdown HUD)
        self.viewfinder = CameraViewfinder(self.controller, self)
        self.viewfinder.set_grid_enabled(self.config.grid_enabled)
        root_layout.addWidget(self.viewfinder, 1)

        # 3. Bottom Controls Deck (Shutter, Mode Switch, Gallery Preview)
        self.controls_bar = CameraControlsBar(self.config, self.controller, self)
        root_layout.addWidget(self.controls_bar)

    def _connect_signals(self):
        # Top Bar
        self.top_bar.settings_requested.connect(self._open_settings)
        self.top_bar.grid_toggled.connect(self.viewfinder.set_grid_enabled)
        self.top_bar.switch_camera_requested.connect(self.controller.switch_to_next_camera)

        # Bottom Controls Bar
        self.controls_bar.shutter_clicked.connect(self._on_shutter_action)
        self.controls_bar.gallery_clicked.connect(self._open_gallery_media)
        self.controls_bar.open_folder_clicked.connect(self._open_camera_folder)

        # Controller recording updates
        self.controller.recording_duration_changed.connect(
            lambda elapsed: self.viewfinder.set_recording_status(True, elapsed)
        )
        self.controller.video_started.connect(self._on_video_started)
        self.controller.video_stopped.connect(self._on_video_stopped)

    # --- Shutter & Timer Handling ---

    def _on_shutter_action(self):
        if self.config.mode == "photo":
            if self.config.timer_seconds > 0:
                self._start_countdown(self.config.timer_seconds)
            else:
                self._execute_photo_capture()
        else:
            # Video mode
            if self.controller.is_recording():
                self.controller.stop_video_recording()
            else:
                self.controller.start_video_recording()

    def _start_countdown(self, seconds: int):
        self._countdown_remaining = seconds
        self.viewfinder.show_countdown(self._countdown_remaining)
        self._countdown_timer.start()

    def _on_countdown_tick(self):
        self._countdown_remaining -= 1
        if self._countdown_remaining > 0:
            self.viewfinder.show_countdown(self._countdown_remaining)
        else:
            self._countdown_timer.stop()
            self.viewfinder.show_countdown(0)
            self._execute_photo_capture()

    def _cancel_countdown(self):
        if self._countdown_timer.isActive():
            self._countdown_timer.stop()
            self.viewfinder.show_countdown(0)

    def _execute_photo_capture(self):
        self.viewfinder.trigger_flash()
        self.controller.capture_photo()

    def _on_video_started(self, path: str):
        self.controls_bar.set_recording(True)
        self.viewfinder.set_recording_status(True, 0)

    def _on_video_stopped(self, path: str):
        self.controls_bar.set_recording(False)
        self.viewfinder.set_recording_status(False, 0)

    # --- In-App Settings Dialog ---

    def _open_settings(self):
        dlg = CameraSettingsDialog(self.config, self.controller, theme=self.theme, parent=self)
        dlg.exec()
        self.viewfinder.set_grid_enabled(self.config.grid_enabled)
        self.top_bar.btn_grid.setChecked(self.config.grid_enabled)
        self.top_bar.update_active_device_name()

    # --- Media & Folder Navigation ---

    def _open_gallery_media(self, file_path: str):
        p = Path(file_path)
        if not p.exists():
            self._open_camera_folder()
            return

        try:
            desk = self.window()
            if hasattr(desk, "bridge") and hasattr(desk.bridge, "launch_app"):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    desk.bridge.launch_app(f"vitre-photos \"{file_path}\"")
                    return
                elif p.suffix.lower() in (".mp4", ".mkv", ".webm", ".avi"):
                    desk.bridge.launch_app(f"vitre-videos \"{file_path}\"")
                    return
        except Exception:
            pass

        QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

    def _open_camera_folder(self):
        target_dir = self.config.video_dir if self.config.mode == "video" else self.config.photo_dir
        p = Path(target_dir)
        p.mkdir(parents=True, exist_ok=True)
        try:
            desk = self.window()
            if hasattr(desk, "bridge") and hasattr(desk.bridge, "launch_app"):
                desk.bridge.launch_app(f"vitre-files \"{str(p)}\"")
                return
        except Exception:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    # --- Keyboard Shortcuts ---

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self._on_shutter_action()
            event.accept()
        elif key == Qt.Key_Escape:
            self._cancel_countdown()
            event.accept()
        else:
            super().keyPressEvent(event)

    def retranslate_ui(self):
        self.top_bar.btn_ratio.setText(self.config.aspect_ratio)
        self.top_bar._update_timer_label()
        self.top_bar.update_active_device_name()
        self.controls_bar.btn_mode_photo.setText(_("Photo"))
        self.controls_bar.btn_mode_video.setText(_("Video"))


# Backward-compatible alias
VitreCameraContentWidget = CameraMainView


__all__ = ["CameraMainView", "VitreCameraContentWidget"]

