# -*- coding: utf-8 -*-
"""
Vitre Videos - Main Window & Content Container
Provides embedded widget factory (create_videos_widget) and standalone window (VitreVideosWindow).
"""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("VitreVideos.Window")

from PySide6.QtCore import Qt, QSize, Signal, QTimer
from PySide6.QtGui import QKeySequence, QShortcut, QColor, QPixmap, QImage
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QMessageBox
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service

from .backend.player_engine import PlayerEngine
from .backend.playlist_loader import PlaylistLoader
from .backend.recent_manager import RecentManager
from .widgets.home_view import HomeView
from .widgets.video_view import VideoView
from .widgets.playlist_sidebar import PlaylistSidebar
from .widgets.info_sidebar import InfoSidebar
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class VideosContentWidget(QWidget):
    """Core embeddable widget housing HomeView and VideoView."""

    title_changed = Signal(str, str)            # (app_title, filename)
    fullscreen_requested = Signal()

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        # Core Engines
        self.engine = PlayerEngine(self)
        self.playlist = PlaylistLoader(self)
        self.recent_manager = RecentManager.instance()

        self._init_ui()
        self._connect_signals()

        if initial_path:
            self.play_video(initial_path)
        else:
            self.show_home()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Stack: 0 = Home View, 1 = Video Player View
        self.stack = QStackedWidget(self)
        main_layout.addWidget(self.stack)

        # Page 0: Landing Home Screen
        self.home_view = HomeView(self)
        self.stack.addWidget(self.home_view)

        # Page 1: Viewer Container (VideoView + Sidebars)
        self.viewer_container = QWidget(self)
        self.viewer_container.setStyleSheet("background: #000000;")
        v_lay = QHBoxLayout(self.viewer_container)
        v_lay.setContentsMargins(0, 0, 0, 0)
        v_lay.setSpacing(0)

        # Center Video View
        self.video_view = VideoView(self.viewer_container)
        v_lay.addWidget(self.video_view, 1)

        # Right Sidebars: Playlist and Info
        self.playlist_sidebar = PlaylistSidebar(self.viewer_container)
        self.playlist_sidebar.setVisible(False)
        v_lay.addWidget(self.playlist_sidebar)

        self.info_sidebar = InfoSidebar(self.viewer_container)
        self.info_sidebar.setVisible(False)
        v_lay.addWidget(self.info_sidebar)

        self.stack.addWidget(self.viewer_container)

        # Bind video output to engine (QVideoWidget or QVideoSink)
        self.engine.set_video_output(self.video_view.video_output)

    def _connect_signals(self):
        # Home View Openers
        self.home_view.video_opened.connect(self.play_video)
        self.home_view.folder_opened.connect(self.open_folder)

        # Video View Requests
        self.video_view.home_requested.connect(self.show_home)
        self.video_view.open_file_requested.connect(self.prompt_open_file)
        self.video_view.fullscreen_requested.connect(self.fullscreen_requested)
        self.video_view.snapshot_requested.connect(self._take_snapshot)

        # Engine -> UI
        self.engine.state_changed.connect(lambda s: self.video_view.set_playing_state(self.engine.is_playing))
        self.engine.media_loaded.connect(lambda _: self.video_view.clear_error())
        self.engine.error_occurred.connect(self._on_player_error)
        self.engine.position_changed.connect(self.video_view.playback_bar.update_position)
        self.engine.duration_changed.connect(self._on_duration_changed)
        self.engine.volume_changed.connect(lambda v: self.video_view.playback_bar.update_volume(v, self.engine.is_muted))
        self.engine.muted_changed.connect(lambda m: self.video_view.playback_bar.update_volume(self.engine.volume, m))
        self.engine.end_of_media_reached.connect(self._on_end_of_media)

        # Playback Bar -> Engine & Sidebars
        bar = self.video_view.playback_bar
        bar.play_toggled.connect(self.engine.toggle)
        bar.seek_requested.connect(self.engine.seek)
        bar.prev_clicked.connect(lambda: self.playlist.prev_video(loop=True))
        bar.next_clicked.connect(lambda: self.playlist.next_video(loop=True))
        bar.step_backward_clicked.connect(lambda: self.engine.step(-10000))
        bar.step_forward_clicked.connect(lambda: self.engine.step(10000))
        bar.volume_changed.connect(self.engine.set_volume)
        bar.mute_toggled.connect(self.engine.toggle_mute)
        bar.speed_changed.connect(self.engine.set_speed)
        bar.loop_mode_toggled.connect(self._toggle_loop_mode)
        bar.playlist_toggled.connect(self.toggle_playlist_sidebar)
        bar.info_toggled.connect(self.toggle_info_sidebar)
        bar.fullscreen_toggled.connect(self.fullscreen_requested)

        # Playlist Loader -> Player & Sidebar
        self.playlist.playlist_changed.connect(self._on_playlist_changed)
        self.playlist.current_index_changed.connect(self._on_playlist_index_changed)
        self.playlist_sidebar.item_selected.connect(self.playlist.set_index)

        # Info Sidebar Open Containing Folder
        self.info_sidebar.open_folder_requested.connect(self.open_folder)

    # -------------------------------------------------------------
    # Navigation & Views
    # -------------------------------------------------------------

    def show_home(self):
        """Switches to landing Home View and stops/pauses playback."""
        if self.engine.is_playing:
            self.engine.pause()
        if self.engine.current_path:
            self.recent_manager.update_position(
                self.engine.current_path,
                self.engine.position,
                self.engine.duration
            )
        self.home_view.refresh_recents()
        self.stack.setCurrentIndex(0)
        self.title_changed.emit(_("Videos"), "")

    def play_video(self, path: Path):
        """Loads and starts playing a video file directly."""
        p = Path(path).resolve()
        if not p.exists() or not p.is_file():
            return

        self.playlist.load_path(p)
        self.engine.load_file(p, auto_play=True)
        self.video_view.set_title(p.name)
        self.recent_manager.add_recent(p)
        self.info_sidebar.update_info(p, self.engine.duration)

        self.stack.setCurrentIndex(1)
        self.title_changed.emit(_("Videos"), p.name)

    def open_folder(self, folder: Path):
        """Loads a folder of videos into playlist."""
        f = Path(folder).resolve()
        if not f.exists() or not f.is_dir():
            return
        self.playlist.load_path(f)
        if self.playlist.current_path:
            self.play_video(self.playlist.current_path)

    def prompt_open_file(self):
        """Opens system file picker to choose a video."""
        self.home_view._on_open_file_clicked()

    def prompt_open_folder(self):
        """Opens system folder picker to choose a video directory."""
        self.home_view._on_open_folder_clicked()

    # -------------------------------------------------------------
    # Controls & Helpers
    # -------------------------------------------------------------

    def _on_duration_changed(self, dur_ms: int):
        self.video_view.playback_bar.update_duration(dur_ms)
        self.info_sidebar.update_info(self.engine.current_path, dur_ms)
        if self.engine.current_path and dur_ms > 0:
            self.recent_manager.update_position(self.engine.current_path, self.engine.position, dur_ms)

    def _on_playlist_changed(self, videos):
        self.playlist_sidebar.set_playlist(videos, self.playlist.current_index)

    def _on_playlist_index_changed(self, index: int, path: Path):
        self.playlist_sidebar.set_current_index(index)
        self.engine.load_file(path, auto_play=True)
        self.video_view.set_title(path.name)
        self.recent_manager.add_recent(path)
        self.info_sidebar.update_info(path, self.engine.duration)
        self.stack.setCurrentIndex(1)
        self.title_changed.emit(_("Videos"), path.name)

    def _on_end_of_media(self):
        # Auto-advance to next video if available
        if self.playlist.count > 1:
            self.playlist.next_video(loop=(self.engine.loop_mode == PlayerEngine.LOOP_ALL))
        elif self.engine.loop_mode == PlayerEngine.LOOP_ALL:
            self.engine.seek(0)
            self.engine.play()

    def _on_player_error(self, err_string: str):
        logger.warning(f"Playback error: {err_string}")
        err_lower = (err_string or "").lower()
        if "moov" in err_lower or "formaterror" in err_lower or "cannot open" in err_lower or "could not open" in err_lower:
            msg = _("This video file is corrupted, incomplete, or contains an unsupported format.")
        else:
            msg = _("An error occurred while playing the video.")
        self.video_view.show_error(msg, detail=err_string)

    def _toggle_loop_mode(self):
        curr = self.engine.loop_mode
        nxt = (curr + 1) % 3
        self.engine.loop_mode = nxt
        self.video_view.playback_bar.update_loop_mode(nxt)

    def toggle_playlist_sidebar(self):
        self.info_sidebar.setVisible(False)
        self.playlist_sidebar.setVisible(not self.playlist_sidebar.isVisible())

    def toggle_info_sidebar(self):
        self.playlist_sidebar.setVisible(False)
        self.info_sidebar.setVisible(not self.info_sidebar.isVisible())

    def _take_snapshot(self):
        """Captures frame preview from current video and saves to disk."""
        pixmap = self.video_view.video_widget.grab()
        if pixmap.isNull():
            return

        suggested_name = f"snapshot_{int(self.engine.position // 1000)}s.png"
        if self.engine.current_path:
            suggested_name = f"{self.engine.current_path.stem}_{suggested_name}"

        filters = f"{_('PNG Image')} (*.png);;{_('JPEG Image')} (*.jpg *.jpeg);;{_('All Files')} (*.*)"
        title = _("Save Snapshot As")
        path = ""
        try:
            from src.vitre_ui.dialogs.dialog import VitreFileDialog
            path, _filter = VitreFileDialog.getSaveFileName(
                self,
                title,
                suggested_name,
                filters
            )
        except Exception:
            from PySide6.QtWidgets import QFileDialog
            path, _filter = QFileDialog.getSaveFileName(
                self,
                title,
                suggested_name,
                filters
            )
        if path:
            pixmap.save(path)

    def retranslate_ui(self):
        self.home_view.retranslate_ui()


class VitreVideosWindow(FrostedGlassMixin, QMainWindow):
    """Standalone top-level window for Vitre Videos."""

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("vitreVideosWindow")
        self.setWindowTitle(_("Videos") + " - Artan Linux")
        self.setMinimumSize(780, 520)
        self.resize(1120, 700)

        self._is_maximized = False
        self._normal_geometry = None

        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Titlebar
        self._init_titlebar(layout)

        # Content widget
        self.content_widget = VideosContentWidget(initial_path=initial_path, theme=theme, parent=central)
        self.content_widget.title_changed.connect(self._on_title_changed)
        self.content_widget.fullscreen_requested.connect(self._toggle_fullscreen)
        layout.addWidget(self.content_widget, 1)

        self._setup_shortcuts()
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def _init_titlebar(self, parent_layout: QVBoxLayout):
        self.titlebar = QFrame(self)
        self.titlebar.setFixedHeight(48)
        self.titlebar.setObjectName("videosTitleBar")
        self.titlebar.setStyleSheet("""
            QFrame#videosTitleBar {
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
            QLabel {
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
        """)

        tb_lay = QHBoxLayout(self.titlebar)
        tb_lay.setContentsMargins(12, 0, 8, 0)
        tb_lay.setSpacing(6)

        # App Icon & Title
        self.icon_lbl = QLabel(self.titlebar)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("video", "#38bdf8", 18))
        tb_lay.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("Videos"), self.titlebar)
        tb_lay.addWidget(self.title_lbl)

        self.file_lbl = QLabel("", self.titlebar)
        self.file_lbl.setStyleSheet("color: #94a3b8; font-weight: 400;")
        tb_lay.addWidget(self.file_lbl)

        tb_lay.addStretch(1)

        # Window Controls: Min, Max, Close
        self.btn_min = QPushButton(self.titlebar)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.showMinimized)
        tb_lay.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = QPushButton(self.titlebar)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#ffffff", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self._toggle_maximize)
        tb_lay.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self.titlebar)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
            }
        """)
        self.btn_close.clicked.connect(self.close)
        tb_lay.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        parent_layout.addWidget(self.titlebar)

    def _setup_shortcuts(self):
        cw = self.content_widget
        QShortcut(QKeySequence("Ctrl+O"), self, cw.prompt_open_file)
        QShortcut(QKeySequence(Qt.Key_Space), self, cw.engine.toggle)
        QShortcut(QKeySequence(Qt.Key_Left), self, lambda: cw.engine.step(-10000))
        QShortcut(QKeySequence(Qt.Key_Right), self, lambda: cw.engine.step(10000))
        QShortcut(QKeySequence(Qt.Key_Up), self, lambda: cw.engine.set_volume(cw.engine.volume + 5))
        QShortcut(QKeySequence(Qt.Key_Down), self, lambda: cw.engine.set_volume(cw.engine.volume - 5))
        QShortcut(QKeySequence(Qt.Key_M), self, cw.engine.toggle_mute)
        QShortcut(QKeySequence(Qt.Key_F11), self, self._toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self._on_escape_pressed)
        QShortcut(QKeySequence(Qt.Key_P), self, cw.toggle_playlist_sidebar)
        QShortcut(QKeySequence(Qt.Key_I), self, cw.toggle_info_sidebar)
        QShortcut(QKeySequence(Qt.Key_S), self, cw._take_snapshot)

    def _on_title_changed(self, app_title: str, file_name: str):
        self.title_lbl.setText(app_title)
        if file_name:
            self.file_lbl.setText(f"—  {file_name}")
            self.setWindowTitle(f"{file_name} - {app_title} - Artan Linux")
        else:
            self.file_lbl.setText("")
            self.setWindowTitle(f"{app_title} - Artan Linux")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.titlebar.setVisible(True)
        else:
            self.showFullScreen()
            self.titlebar.setVisible(False)

    def _update_titlebar_corners(self, is_max: bool):
        rad = "0px" if is_max else "12px"
        self.titlebar.setStyleSheet(f"""
            QFrame#videosTitleBar {{
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: {rad};
                border-top-right-radius: {rad};
            }}
            QLabel {{
                color: #ffffff;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.10);
            }}
        """)

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        self._update_titlebar_corners(self._frosted_is_maximized())
        self.update()

    def _on_escape_pressed(self):
        if self.isFullScreen():
            self._toggle_fullscreen()
        elif self.content_widget.stack.currentIndex() == 1:
            self.content_widget.show_home()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            enable_window_blur(self, "vitre-videos")
        except Exception:
            pass


def create_videos_widget(initial_path: Optional[Path] = None, theme=None) -> VideosContentWidget:
    """Embedded widget factory for VitreWindowContainer."""
    return VideosContentWidget(initial_path=initial_path, theme=theme)
