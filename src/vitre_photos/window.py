# -*- coding: utf-8 -*-
"""
Vitre Photos - Main Window & Embedded Content Widget
Houses the interactive photo canvas, floating acrylic toolbar,
bottom filmstrip, edit sidebar, metadata inspector, GIF playback engine,
and landing Home View.
"""

import os
import sys
from pathlib import Path
from typing import Optional, List

from PySide6.QtCore import Qt, QSize, QPoint, QRect, QTimer, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QFileDialog, QMessageBox, QStackedWidget
)
from PySide6.QtGui import QPainter, QColor, QKeySequence, QShortcut, QIcon

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import VitreMessageBox
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag

from .backend.image_engine import ImageEngine, MarkupItem
from .backend.gallery_loader import GalleryLoader, SUPPORTED_EXTENSIONS
from .backend.recent_manager import RecentManager
from .backend.gif_player import GifPlayer
from .widgets.canvas import PhotoCanvas
from .widgets.toolbar import PhotosToolbar
from .widgets.filmstrip import FilmstripWidget
from .widgets.edit_sidebar import EditSidebar
from .widgets.info_sidebar import InfoSidebar
from .widgets.home_view import HomeView
from .widgets.gif_toolbar import GifToolbar


class PhotosContentWidget(QWidget):
    """
    Core content widget for Vitre Photos. Can be embedded directly inside
    the Vitre Desktop Window Manager or housed within a standalone window.
    """
    title_changed = Signal(str, str)  # (app_title, file_name)

    def __init__(self, initial_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("photosContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        # Core Engines
        self.engine = ImageEngine(self)
        self.loader = GalleryLoader(self)
        self.gif_player = GifPlayer(self)
        self.recent_manager = RecentManager.instance()

        # Slideshow timer
        self._slideshow_timer = QTimer(self)
        self._slideshow_timer.setInterval(3000)
        self._slideshow_timer.timeout.connect(self._on_slideshow_tick)
        self._is_slideshow = False

        self._init_ui()
        self._connect_signals()

        if initial_path:
            self.open_path(initial_path)
        else:
            self.show_home()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Stacked pages: 0 = Home View, 1 = Viewer & Editor
        self.stack = QStackedWidget(self)
        main_layout.addWidget(self.stack)

        # Page 0: Home View
        self.home_view = HomeView(self)
        self.stack.addWidget(self.home_view)

        # Page 1: Viewer Container
        self.viewer_container = QWidget(self)
        self.viewer_container.setStyleSheet("background: transparent;")
        v_layout = QVBoxLayout(self.viewer_container)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_layout.setSpacing(0)

        # 1. Floating / Docked Toolbar
        self.toolbar = PhotosToolbar(self.viewer_container)
        v_layout.addWidget(self.toolbar)

        # 2. Middle Area: Canvas + Sidebars
        middle_widget = QWidget(self.viewer_container)
        middle_widget.setStyleSheet("background: transparent;")
        mid_layout = QHBoxLayout(middle_widget)
        mid_layout.setContentsMargins(0, 0, 0, 0)
        mid_layout.setSpacing(0)

        # Edit sidebar (left)
        self.edit_sidebar = EditSidebar(middle_widget)
        self.edit_sidebar.setVisible(False)
        mid_layout.addWidget(self.edit_sidebar)

        # Canvas container (holds canvas + overlay gif toolbar)
        canvas_container = QWidget(middle_widget)
        canvas_container.setStyleSheet("background: transparent;")
        c_layout = QVBoxLayout(canvas_container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(0)

        self.canvas = PhotoCanvas(canvas_container)
        c_layout.addWidget(self.canvas, 1)

        # GIF Floating Toolbar (above filmstrip)
        self.gif_toolbar_container = QWidget(canvas_container)
        self.gif_toolbar_container.setStyleSheet("background: transparent;")
        gt_layout = QHBoxLayout(self.gif_toolbar_container)
        gt_layout.setContentsMargins(0, 0, 0, 10)
        gt_layout.setAlignment(Qt.AlignCenter)
        self.gif_toolbar = GifToolbar(self.gif_toolbar_container)
        self.gif_toolbar.setFixedWidth(460)
        gt_layout.addWidget(self.gif_toolbar)
        self.gif_toolbar_container.setVisible(False)
        c_layout.addWidget(self.gif_toolbar_container)

        mid_layout.addWidget(canvas_container, 1)

        # Info sidebar (right)
        self.info_sidebar = InfoSidebar(middle_widget)
        self.info_sidebar.setVisible(False)
        mid_layout.addWidget(self.info_sidebar)

        v_layout.addWidget(middle_widget, 1)

        # 3. Bottom: Filmstrip
        self.filmstrip = FilmstripWidget(self.loader, self.viewer_container)
        v_layout.addWidget(self.filmstrip)

        self.stack.addWidget(self.viewer_container)

    def _connect_signals(self):
        # Home view events
        self.home_view.photo_opened.connect(self.open_path)
        self.home_view.folder_opened.connect(self.open_path)

        # Engine -> Canvas & Toolbars
        self.engine.image_changed.connect(lambda pm: self.canvas.set_pixmap(pm, keep_transform=True))
        self.engine.history_changed.connect(self.toolbar.update_history_state)
        self.canvas.zoom_changed.connect(self.toolbar.update_zoom_display)

        # Canvas events
        self.canvas.request_next.connect(self.loader.next_image)
        self.canvas.request_prev.connect(self.loader.prev_image)

        # Loader -> Engine
        self.loader.current_index_changed.connect(self._on_current_image_changed)

        # Toolbar actions
        self.toolbar.home_clicked.connect(self.show_home)
        self.toolbar.prev_clicked.connect(self.loader.prev_image)
        self.toolbar.next_clicked.connect(self.loader.next_image)
        self.toolbar.zoom_in_clicked.connect(self.canvas.zoom_in)
        self.toolbar.zoom_out_clicked.connect(self.canvas.zoom_out)
        self.toolbar.zoom_fit_clicked.connect(self.canvas.zoom_to_fit)
        self.toolbar.zoom_100_clicked.connect(self.canvas.zoom_100)
        self.toolbar.rotate_left_clicked.connect(lambda: self.engine.rotate_90(clockwise=False))
        self.toolbar.rotate_right_clicked.connect(lambda: self.engine.rotate_90(clockwise=True))
        self.toolbar.flip_h_clicked.connect(lambda: self.engine.flip(horizontal=True))
        self.toolbar.slideshow_clicked.connect(self._toggle_slideshow)
        self.toolbar.fullscreen_clicked.connect(self._toggle_fullscreen)
        self.toolbar.edit_toggled.connect(self._on_edit_toggled)
        self.toolbar.info_toggled.connect(self._on_info_toggled)
        self.toolbar.filmstrip_toggled.connect(self._on_filmstrip_toggled)
        self.toolbar.undo_clicked.connect(self.engine.undo)
        self.toolbar.redo_clicked.connect(self.engine.redo)
        self.toolbar.save_clicked.connect(self._on_save_clicked)
        self.toolbar.save_as_clicked.connect(self._on_save_as_clicked)
        self.toolbar.delete_clicked.connect(self._on_delete_clicked)

        # Filmstrip
        self.filmstrip.item_selected.connect(self.loader.set_index)

        # Edit sidebar signals
        self.edit_sidebar.crop_aspect_changed.connect(self.canvas.set_crop_aspect_ratio)
        self.edit_sidebar.rotate_left_requested.connect(lambda: self.engine.rotate_90(clockwise=False))
        self.edit_sidebar.rotate_right_requested.connect(lambda: self.engine.rotate_90(clockwise=True))
        self.edit_sidebar.flip_h_requested.connect(lambda: self.engine.flip(horizontal=True))
        self.edit_sidebar.flip_v_requested.connect(lambda: self.engine.flip(horizontal=False))
        self.edit_sidebar.straighten_changed.connect(self.engine.straighten)
        self.edit_sidebar.apply_crop_requested.connect(self._on_apply_crop)
        self.edit_sidebar.cancel_crop_requested.connect(self._on_cancel_crop)
        self.edit_sidebar.markup_tool_changed.connect(self.canvas.set_markup_tool)
        self.edit_sidebar.resize_requested.connect(self.engine.resize_image)

        # Adjustments & Filters in edit sidebar
        for adj_name in ("brightness", "contrast", "saturation", "exposure", "warmth", "tint"):
            slider = getattr(self.edit_sidebar, f"slider_{adj_name}", None)
            if slider:
                slider.valueChanged.connect(
                    lambda val, k=adj_name: self.engine.set_adjustment(k, val)
                )

        self.edit_sidebar.filter_selected.connect(self.engine.set_filter)
        self.edit_sidebar.reset_adjustments_requested.connect(self.engine.revert_to_original)

        # Info sidebar
        self.info_sidebar.btn_close.clicked.connect(lambda: self.info_sidebar.setVisible(False))
        self.info_sidebar.set_wallpaper_requested.connect(self._set_as_wallpaper)
        self.info_sidebar.open_folder_requested.connect(self._open_containing_folder)

        # GIF Player & Toolbar
        self.gif_player.frame_ready.connect(lambda pm: self.canvas.set_pixmap(pm, keep_transform=True))
        self.gif_player.frame_index_changed.connect(self.gif_toolbar.update_frame)
        self.gif_player.playback_state_changed.connect(self.gif_toolbar.set_playing_state)
        self.gif_toolbar.play_toggled.connect(self.gif_player.toggle)
        self.gif_toolbar.step_prev_clicked.connect(self.gif_player.step_backward)
        self.gif_toolbar.step_next_clicked.connect(self.gif_player.step_forward)
        self.gif_toolbar.frame_seek_requested.connect(self.gif_player.jump_to_frame)
        self.gif_toolbar.speed_changed.connect(self.gif_player.set_speed)

    # -------------------------------------------------------------
    # Navigation & Views
    # -------------------------------------------------------------

    def show_home(self):
        """Switches to landing Home View."""
        if self._is_slideshow:
            self.stop_slideshow()
        self.gif_player.stop()
        self.gif_toolbar_container.setVisible(False)
        self.home_view.refresh_recents()
        self.stack.setCurrentIndex(0)
        self.title_changed.emit(_("Photos"), "")

    @property
    def current_path(self) -> Optional[Path]:
        return self.loader.current_path

    @property
    def is_slideshow_active(self) -> bool:
        return self._is_slideshow

    def start_slideshow(self):
        if not self._is_slideshow:
            self._toggle_slideshow()

    def stop_slideshow(self):
        if self._is_slideshow:
            self._toggle_slideshow()

    def toggle_info_sidebar(self):
        self._on_info_toggled()

    def toggle_edit_sidebar(self):
        new_state = self.edit_sidebar.isHidden()
        self.toolbar.is_edit_mode = new_state
        self.toolbar.btn_edit.setChecked(new_state)
        self._on_edit_toggled(new_state)

    def open_path(self, path: Path):
        p = Path(path).resolve()
        if not p.exists():
            return

        if p.is_dir():
            self.loader.load_path(p)
            self.stack.setCurrentIndex(1)
            return

        # Check for animated GIF
        is_gif = (p.suffix.lower() == ".gif")
        if is_gif and self.gif_player.load(p):
            self.loader.load_path(p)
            self.gif_toolbar_container.setVisible(True)
            self.toolbar.btn_edit.setEnabled(False)  # editing animated GIF not allowed
            self.stack.setCurrentIndex(1)
            self.title_changed.emit(_("Photos"), p.name)
            # Add to recents
            self.recent_manager.add_recent(p)
            self.info_sidebar.update_info(p, None)
            return

        # Static Image
        self.gif_player.stop()
        self.gif_toolbar_container.setVisible(False)
        self.toolbar.btn_edit.setEnabled(True)
        self.loader.load_path(p)
        self.stack.setCurrentIndex(1)

    def _on_current_image_changed(self, index: int, filepath: Path):
        # Check if GIF
        is_gif = (filepath.suffix.lower() == ".gif")
        if is_gif and self.gif_player.load(filepath):
            self.gif_toolbar_container.setVisible(True)
            self.toolbar.btn_edit.setEnabled(False)
            self.title_changed.emit(_("Photos"), filepath.name)
            self.toolbar.update_counter(index, self.loader.count)
            self.recent_manager.add_recent(filepath)
            self.info_sidebar.update_info(filepath, None)
            return

        self.gif_player.stop()
        self.gif_toolbar_container.setVisible(False)
        self.toolbar.btn_edit.setEnabled(True)

        success = self.engine.load_file(filepath)
        if success:
            self.canvas.set_pixmap(self.engine.display_pixmap, keep_transform=False)
            self.title_changed.emit(_("Photos"), filepath.name)
            self.toolbar.update_counter(index, self.loader.count)
            self.info_sidebar.update_info(filepath, self.engine.display_pixmap)
            self.edit_sidebar.update_image_dimensions(self.engine.width, self.engine.height)
            self.recent_manager.add_recent(filepath, self.engine.width, self.engine.height)

    # -------------------------------------------------------------
    # Editor Toggles & Handlers
    # -------------------------------------------------------------

    def _on_edit_toggled(self, is_editing: bool):
        self.edit_sidebar.setVisible(is_editing)
        if is_editing:
            self.info_sidebar.setVisible(False)
            self._update_canvas_mode_for_active_tab()
        else:
            self.canvas.set_mode(PhotoCanvas.MODE_VIEW)

    def _update_canvas_mode_for_active_tab(self):
        idx = self.edit_sidebar.tabs.currentIndex()
        if idx == 0:  # Crop
            self.canvas.set_mode(PhotoCanvas.MODE_CROP)
        elif idx == 3:  # Markup
            self.canvas.set_mode(PhotoCanvas.MODE_MARKUP)
        else:
            self.canvas.set_mode(PhotoCanvas.MODE_VIEW)

    def _on_info_toggled(self):
        new_vis = self.info_sidebar.isHidden()
        self.info_sidebar.setVisible(new_vis)
        if new_vis:
            self.edit_sidebar.setVisible(False)
            self.toolbar.is_edit_mode = False
            self.toolbar.btn_edit.setText(_("Edit"))
            self.canvas.set_mode(PhotoCanvas.MODE_VIEW)

    def _on_filmstrip_toggled(self):
        self.filmstrip.setVisible(self.filmstrip.isHidden())

    def _on_apply_crop(self):
        crop_rect = self.canvas.get_crop_image_rect()
        if not crop_rect.isEmpty():
            self.engine.crop(crop_rect)
            self.canvas.set_mode(PhotoCanvas.MODE_VIEW)
            self.canvas.zoom_to_fit()

    def _on_cancel_crop(self):
        self.canvas.set_mode(PhotoCanvas.MODE_VIEW)

    # -------------------------------------------------------------
    # File Operations
    # -------------------------------------------------------------

    def _on_save_clicked(self):
        if not self.engine.has_image:
            return
        if self.engine.save():
            self.toolbar.btn_save.setText(_("✓ Saved"))
            QTimer.singleShot(1500, lambda: self.toolbar.btn_save.setText(""))

    def prompt_open_file(self):
        """Triggers the system file picker to open a photo."""
        self.home_view._on_open_file_clicked()

    def prompt_open_folder(self):
        """Triggers the system folder picker to open a directory."""
        self.home_view._on_open_folder_clicked()

    def _on_save_as_clicked(self):
        if not self.engine.has_image:
            return
        initial_dir = str(self.engine.filepath) if self.engine.filepath else ""
        filters = (
            f"{_('PNG Image')} (*.png);;"
            f"{_('JPEG Image')} (*.jpg *.jpeg);;"
            f"{_('WebP Image')} (*.webp);;"
            f"{_('BMP Image')} (*.bmp);;"
            f"{_('All Files')} (*.*)"
        )
        title = _("Save Image As")
        path = ""
        try:
            from src.vitre_ui.dialogs.dialog import VitreFileDialog
            path, _filter = VitreFileDialog.getSaveFileName(
                self,
                title,
                initial_dir,
                filters
            )
        except Exception:
            path, _filter = QFileDialog.getSaveFileName(
                self,
                title,
                initial_dir,
                filters
            )
        if path:
            self.engine.save(Path(path))

    def _on_delete_clicked(self):
        if not self.loader.current_path:
            return
        target = self.loader.current_path
        ret = VitreMessageBox.question(
            self,
            _("Delete Image"),
            _("Are you sure you want to move '{name}' to trash?").format(name=target.name),
            VitreMessageBox.Yes | VitreMessageBox.No
        )
        if ret == VitreMessageBox.Yes:
            try:
                import send2trash
                send2trash.send2trash(str(target))
            except Exception:
                try:
                    target.unlink()
                except Exception as e:
                    VitreMessageBox.warning(self, _("Error"), str(e))
                    return
            self.recent_manager.remove_recent(target)
            self.loader.rescan()

    def _set_as_wallpaper(self, img_path: Path):
        try:
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            wallpaper_service.set_wallpaper(str(img_path))
            VitreMessageBox.information(self, _("Wallpaper"), _("Desktop wallpaper updated successfully."))
        except Exception:
            import subprocess
            try:
                subprocess.Popen(["swaybg", "-i", str(img_path), "-m", "fill"])
            except Exception:
                pass

    def _open_containing_folder(self, img_path: Path):
        try:
            import subprocess
            if sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{img_path}"])
            else:
                subprocess.Popen(["vitre-files", str(img_path.parent)])
        except Exception:
            pass

    # -------------------------------------------------------------
    # Slideshow
    # -------------------------------------------------------------

    def _toggle_slideshow(self):
        self._is_slideshow = not self._is_slideshow
        parent_win = self.window()
        if self._is_slideshow:
            if parent_win:
                parent_win.showFullScreen()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(False)
            self.filmstrip.setVisible(False)
            self.edit_sidebar.setVisible(False)
            self.info_sidebar.setVisible(False)
            self.toolbar.btn_slideshow.setIcon(SvgIconHelper.icon("pause", "#ffffff", 16))
            self._slideshow_timer.start()
        else:
            if parent_win:
                parent_win.showNormal()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(True)
            self.filmstrip.setVisible(True)
            self.toolbar.btn_slideshow.setIcon(SvgIconHelper.icon("play", "#e2e8f0", 16))
            self._slideshow_timer.stop()

    def _on_slideshow_tick(self):
        self.loader.next_image()

    def _toggle_fullscreen(self):
        parent_win = self.window()
        if parent_win:
            if parent_win.isFullScreen():
                parent_win.showNormal()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(True)
            else:
                parent_win.showFullScreen()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(False)

    def retranslate_ui(self):
        self.home_view.retranslate_ui()
        self.toolbar.retranslate_ui()
        self.gif_toolbar.retranslate_ui()

    # Drag and Drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            path = Path(urls[0].toLocalFile())
            self.open_path(path)


def create_photos_widget(initial_path: Optional[Path] = None, theme=None) -> PhotosContentWidget:
    """Factory function to instantiate embedded Vitre Photos widget for desktop window manager."""
    return PhotosContentWidget(initial_path=initial_path, theme=theme)


class _PhotosTitleBar(QFrame):
    """Draggable acrylic titlebar for standalone Vitre Photos window."""
    def __init__(self, window: "VitrePhotosWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(48)
        self.setObjectName("photosTitleBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QFrame#photosTitleBar {
                background: rgba(10, 15, 26, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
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

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 8, 0)
        lay.setSpacing(8)

        # Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("image", "#ffffff", 16))
        lay.addWidget(self.icon_lbl)

        # Title
        self.title_lbl = QLabel(_("Photos"), self)
        self.title_lbl.setStyleSheet("font-weight: 700; color: #f8fafc;")
        self.title_label = self.title_lbl
        lay.addWidget(self.title_lbl)

        self.file_lbl = QLabel("", self)
        self.file_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        lay.addWidget(self.file_lbl)

        lay.addStretch(1)

        # Window control buttons
        for name, tip, cb in [
            ("window_minimize", _("Minimize"), self.window.showMinimized),
            ("window_maximize", _("Maximize"), self.window._toggle_maximize),
            ("window_close", _("Close"), self.window.close),
        ]:
            btn = QPushButton(self)
            btn.setFixedSize(28, 28)
            btn.setIcon(SvgIconHelper.icon(name, "#ffffff", 12))
            btn.setIconSize(QSize(12, 12))
            btn.setToolTip(tip)
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn.clicked.connect(cb)
            lay.addWidget(btn, 0, Qt.AlignVCenter)
            if name == "window_maximize":
                self.btn_max = btn
            elif name == "window_close":
                btn.setStyleSheet("""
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

        self._drag_pos = None

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def set_maximized(self, is_max: bool):
        rad = "0px" if is_max else "12px"
        self.setStyleSheet(f"""
            QFrame#photosTitleBar {{
                background: rgba(10, 15, 26, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: {rad};
                border-top-right-radius: {rad};
            }}
            QLabel {{
                color: #e2e8f0;
                font-size: 12px;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.1);
            }}
        """)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            e.accept()


class VitrePhotosWindow(FrostedGlassMixin, QMainWindow):
    """Standalone window housing the custom titlebar and PhotosContentWidget."""
    def __init__(self, initial_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Photos") + " - Artan Linux")
        self.setMinimumSize(850, 560)
        self.resize(1120, 720)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        self._is_maximized = False
        self._normal_geometry = QRect()

        self._init_ui(initial_path)
        self._setup_shortcuts()
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def _init_ui(self, initial_path: Optional[Path]):
        central = QWidget(self)
        central.setObjectName("photosCentralWidget")
        central.setStyleSheet("""
            QWidget#photosCentralWidget { background: transparent; }
        """)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.titlebar = _PhotosTitleBar(self, central)
        layout.addWidget(self.titlebar)

        # Core content widget
        self.content_widget = PhotosContentWidget(initial_path=initial_path, parent=central)
        self.content_widget.title_changed.connect(self._on_title_changed)
        layout.addWidget(self.content_widget, 1)

    def _setup_shortcuts(self):
        cw = self.content_widget
        QShortcut(QKeySequence("Ctrl+O"), self, cw.prompt_open_file)
        QShortcut(QKeySequence(Qt.Key_Left), self, cw.loader.prev_image)
        QShortcut(QKeySequence(Qt.Key_Right), self, cw.loader.next_image)
        QShortcut(QKeySequence("Ctrl+="), self, cw.canvas.zoom_in)
        QShortcut(QKeySequence("Ctrl++"), self, cw.canvas.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self, cw.canvas.zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self, cw.canvas.zoom_to_fit)
        QShortcut(QKeySequence("Ctrl+1"), self, cw.canvas.zoom_100)
        QShortcut(QKeySequence("Ctrl+L"), self, lambda: cw.engine.rotate_90(clockwise=False))
        QShortcut(QKeySequence("Ctrl+R"), self, lambda: cw.engine.rotate_90(clockwise=True))
        QShortcut(QKeySequence("Ctrl+S"), self, cw._on_save_clicked)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, cw._on_save_as_clicked)
        QShortcut(QKeySequence("Ctrl+Z"), self, cw.engine.undo)
        QShortcut(QKeySequence("Ctrl+Y"), self, cw.engine.redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, cw.engine.redo)
        QShortcut(QKeySequence("F5"), self, cw._toggle_slideshow)
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key_F), self, cw._on_filmstrip_toggled)
        QShortcut(QKeySequence(Qt.Key_I), self, cw._on_info_toggled)
        QShortcut(QKeySequence(Qt.Key_E), self, cw.toolbar._toggle_edit_mode)
        QShortcut(QKeySequence(Qt.Key_Delete), self, cw._on_delete_clicked)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self._on_escape_pressed)
        QShortcut(QKeySequence(Qt.Key_Space), self, cw.gif_player.toggle)

    def _on_title_changed(self, app_title: str, file_name: str):
        self.titlebar.title_lbl.setText(app_title)
        if file_name:
            self.titlebar.file_lbl.setText(f"—  {file_name}")
            self.setWindowTitle(f"{file_name} - {app_title} - Artan Linux")
        else:
            self.titlebar.file_lbl.setText("")
            self.setWindowTitle(f"{app_title} - Artan Linux")

    # Delegate pass-through properties & methods for backward compatibility
    @property
    def current_path(self) -> Optional[Path]:
        return self.content_widget.current_path

    @property
    def is_slideshow_active(self) -> bool:
        return self.content_widget.is_slideshow_active

    @property
    def engine(self):
        return self.content_widget.engine

    @property
    def loader(self):
        return self.content_widget.loader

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
        return self.content_widget.gif_player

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
        self.setWindowTitle(_("Photos") + " - Artan Linux")
        self.titlebar.title_lbl.setText(_("Photos"))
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
            self.titlebar.setVisible(True)
        else:
            self.showFullScreen()
            self.titlebar.setVisible(False)

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())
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
