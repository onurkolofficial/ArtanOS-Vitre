# -*- coding: utf-8 -*-
"""
Vitre Camera - Main Window and Embedded Content Widget
Integrates TopBar, Live Viewfinder with HUD overlays, and Bottom Controls Deck
with countdown timer management, shutter execution, and settings modal.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QTimer, QUrl, QPoint
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QSizePolicy
)
from PySide6.QtGui import QCursor, QIcon, QMouseEvent, QDesktopServices

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur

from src.vitre_camera.models import CameraConfig
from src.vitre_camera.controller import CameraController
from src.vitre_camera.widgets.viewfinder import CameraViewfinder
from src.vitre_camera.widgets.top_bar import CameraTopBar
from src.vitre_camera.widgets.controls_bar import CameraControlsBar
from src.vitre_camera.widgets.settings_dialog import CameraSettingsDialog
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class VitreCameraContentWidget(QWidget):
    """
    Core camera suite widget.
    Can run embedded inside the Vitre Window Manager container or
    standalone within VitreCameraWindow.
    """
    DEFAULT_WIDTH = 840
    DEFAULT_HEIGHT = 620

    def __init__(self, theme=None, parent=None):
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
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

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

        # Attempt launching native Vitre Photos or Vitre Videos via bridge or desktop services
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


class _CameraTitleBar(QWidget):
    """Integrated drag-enabled title bar for standalone window."""
    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self._drag_pos = None
        self.setObjectName("cameraTitleBar")
        self.setFixedHeight(48)
        self.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(255, 255, 255, 0.08);")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # Icon
        self.lbl_icon = QLabel()
        self.lbl_icon.setPixmap(SvgIconHelper.pixmap("camera", "#38bdf8", 16))
        layout.addWidget(self.lbl_icon)

        # Title
        self.lbl_title = QLabel(_("Camera"))
        self.lbl_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #f1f5f9;")
        layout.addWidget(self.lbl_title)

        layout.addStretch(1)

        # Close button
        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(239, 68, 68, 0.88); }
        """)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        self._drag_pos = None
        e.accept()


class VitreCameraWindow(FrostedGlassMixin, QMainWindow):
    """Standalone window hosting _CameraTitleBar and VitreCameraContentWidget."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Camera") + " - Artan Linux")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(VitreCameraContentWidget.DEFAULT_WIDTH, VitreCameraContentWidget.DEFAULT_HEIGHT)
        self.setMinimumSize(480, 420)

        self._init_ui()
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "title_bar", None))

    def _init_ui(self):
        central = QWidget(self)
        central.setObjectName("cameraCentralWidget")
        central.setStyleSheet("""
            QWidget#cameraCentralWidget { background: transparent; }
        """)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.title_bar = _CameraTitleBar(self, central)
        layout.addWidget(self.title_bar)

        # Main Content Widget
        self.content_widget = VitreCameraContentWidget(parent=central)
        layout.addWidget(self.content_widget, 1)

        try:
            enable_window_blur(self)
        except Exception:
            pass


def create_camera_widget(theme=None) -> VitreCameraContentWidget:
    """Factory function for creating an embedded Camera widget in the Window Manager."""
    return VitreCameraContentWidget(theme=theme)
