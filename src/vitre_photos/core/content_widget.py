# -*- coding: utf-8 -*-
"""
Vitre Photos - PhotosContentWidget
Embeddable core content widget. Houses the stacked views (Home View / Viewer),
canvas, sidebars, filmstrip, and toolbar. All UI is built with Vitre UI
components and themed via VitreTheme / design tokens.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QRect, Signal, QTimer
from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QHBoxLayout, QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_ui import VitreWidget, VitreStack
from src.vitre_photos.layouts import (
    PhotosToolbar,
    FilmstripWidget,
    EditSidebar,
    InfoSidebar,
    HomeView,
)
from src.vitre_photos.views.canvas import PhotoCanvas
from src.vitre_photos.views.gif_toolbar import GifToolbar
from .constants import PHOTO_FILMSTRIP_HEIGHT, PHOTO_SPACING_XL, PHOTO_SPACING_LG
from .service import PhotosService


class PhotosContentWidget(FrostedGlassMixin, VitreWidget):
    """
    Core embeddable content widget for Vitre Photos.
    Can be hosted directly inside the Vitre Desktop Window Manager or within a
    standalone VitrePhotosWindow.
    """

    title_changed = Signal(str, str)  # (app_title, file_name)

    def __init__(
        self,
        initial_path: Optional[Path] = None,
        theme=None,
        parent=None,
    ):
        super().__init__(parent=parent, id="photosContentWidget")
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)

        # Service layer (orchestrates engines)
        self.service = PhotosService(self)

        # Slideshow state
        self._is_slideshow = False

        self._init_ui()
        self._connect_signals()

        if initial_path:
            self.open_path(initial_path)
        else:
            self.show_home()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Stacked pages: 0 = Home View, 1 = Viewer & Editor
        self.stack = QStackedWidget(self)
        self.main_layout.addWidget(self.stack)

        # Page 0: Home View
        self.home_view = HomeView(self)
        self.stack.addWidget(self.home_view)

        # Page 1: Viewer Container
        self.viewer_container = QWidget(self)
        self.viewer_container.setStyleSheet("background: transparent;")
        v_layout = QVBoxLayout(self.viewer_container)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_layout.setSpacing(0)

        # 2. Toolbar
        self.toolbar = PhotosToolbar(self.viewer_container)
        v_layout.addWidget(self.toolbar)

        # 3. Middle Area: Canvas + Sidebars
        middle_widget = QWidget(self.viewer_container)
        middle_widget.setStyleSheet("background: transparent;")
        mid_layout = QVBoxLayout(middle_widget)  # vertical stack: canvas over filmstrip
        mid_layout.setContentsMargins(0, 0, 0, 0)
        mid_layout.setSpacing(0)

        # Canvas container (holds canvas + overlay gif toolbar)
        canvas_container = QWidget(middle_widget)
        canvas_container.setStyleSheet("background: transparent;")
        c_layout = QVBoxLayout(canvas_container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(0)

        self.canvas = PhotoCanvas(canvas_container, id="photosCanvas")
        c_layout.addWidget(self.canvas, 1)

        # GIF Floating Toolbar (above filmstrip area)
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

        # Sidebars (overlaid or adjacent - kept simple: left edit, right info)
        self.edit_sidebar = EditSidebar(self.service.engine, middle_widget)
        self.edit_sidebar.setVisible(False)
        mid_layout.addWidget(self.edit_sidebar)

        self.info_sidebar = InfoSidebar(middle_widget)
        self.info_sidebar.setVisible(False)
        mid_layout.addWidget(self.info_sidebar)

        v_layout.addWidget(middle_widget, 1)

        # 4. Bottom: Filmstrip
        self.filmstrip = FilmstripWidget(self.service.loader, self.viewer_container)
        v_layout.addWidget(self.filmstrip)

        self.stack.addWidget(self.viewer_container)

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------
    def _connect_signals(self):
        # Home view events
        self.home_view.photo_opened.connect(self.open_path)
        self.home_view.folder_opened.connect(self.open_path)

        # Service -> Canvas
        self.service.image_changed.connect(
            lambda pm: self.canvas.set_pixmap(pm, keep_transform=True)
        )
        self.canvas.zoom_changed.connect(lambda z: None)  # Zoom label kaldırıldı

        # Canvas events
        self.canvas.request_next.connect(self.service.next_image)
        self.canvas.request_prev.connect(self.service.prev_image)

        # Toolbar actions
        self.toolbar.home_clicked.connect(self.show_home)
        self.toolbar.print_clicked.connect(self._on_print_clicked)
        self.toolbar.share_clicked.connect(self._on_share_clicked)
        self.toolbar.fullscreen_clicked.connect(self._toggle_fullscreen)
        self.toolbar.delete_clicked.connect(self._on_delete_clicked)
        self.toolbar.rotate_clicked.connect(
            lambda: self.service.rotate_90(clockwise=True)
        )
        self.toolbar.edit_toggled.connect(self._on_edit_toggled)
        self.toolbar.filmstrip_toggled.connect(self._on_filmstrip_toggled)
        self.toolbar.info_toggled.connect(self._on_info_toggled)

        # Filmstrip
        self.filmstrip.item_selected.connect(self.service.loader.set_index)

        # Edit sidebar signals
        self.edit_sidebar.crop_aspect_changed.connect(
            self.canvas.set_crop_aspect_ratio
        )
        self.edit_sidebar.rotate_left_requested.connect(
            lambda: self.service.rotate_90(clockwise=False)
        )
        self.edit_sidebar.rotate_right_requested.connect(
            lambda: self.service.rotate_90(clockwise=True)
        )
        self.edit_sidebar.flip_h_requested.connect(lambda: self.service.flip(horizontal=True))
        self.edit_sidebar.flip_v_requested.connect(lambda: self.service.flip(horizontal=False))
        self.edit_sidebar.straighten_changed.connect(self.service.engine.straighten)
        self.edit_sidebar.apply_crop_requested.connect(self._on_apply_crop)
        self.edit_sidebar.cancel_crop_requested.connect(self._on_cancel_crop)
        self.edit_sidebar.markup_tool_changed.connect(self.canvas.set_markup_tool)
        self.edit_sidebar.resize_requested.connect(self.service.engine.resize_image)

        # Adjustments & Filters
        for adj_name in ("brightness", "contrast", "saturation", "exposure", "warmth", "tint"):
            slider = getattr(self.edit_sidebar, f"slider_{adj_name}", None)
            if slider:
                slider.valueChanged.connect(
                    lambda val, k=adj_name: self.service.engine.set_adjustment(k, val)
                )

        self.edit_sidebar.filter_selected.connect(self.service.engine.set_filter)
        self.edit_sidebar.reset_adjustments_requested.connect(
            self.service.engine.revert_to_original
        )

        # Info sidebar
        self.info_sidebar.btn_close.clicked.connect(
            lambda: self.info_sidebar.setVisible(False)
        )
        self.info_sidebar.set_wallpaper_requested.connect(self._set_as_wallpaper)
        self.info_sidebar.open_folder_requested.connect(self._open_containing_folder)

        # GIF Player & Toolbar
        self.service.gif_frame_ready.connect(
            lambda pm: self.canvas.set_pixmap(pm, keep_transform=True)
        )
        self.service.gif_frame_index_changed.connect(self.gif_toolbar.update_frame)
        self.service.playback_state_changed.connect(
            self.gif_toolbar.set_playing_state
        )
        self.gif_toolbar.play_toggled.connect(self.service.gif_player.toggle)
        self.gif_toolbar.step_prev_clicked.connect(self.service.gif_player.step_backward)
        self.gif_toolbar.step_next_clicked.connect(self.service.gif_player.step_forward)
        self.gif_toolbar.frame_seek_requested.connect(self.service.gif_player.jump_to_frame)
        self.gif_toolbar.speed_changed.connect(self.service.gif_player.set_speed)

        # Service title changes
        self.service.title_changed.connect(self.title_changed.emit)

    # ------------------------------------------------------------------
    # Navigation & Views
    # ------------------------------------------------------------------
    def show_home(self):
        if self._is_slideshow:
            self.stop_slideshow()
        self.service.gif_player.stop()
        self.gif_toolbar_container.setVisible(False)
        self.home_view.refresh_recents()
        self.stack.setCurrentIndex(0)
        self.title_changed.emit(_("Photos"), "")

    @property
    def current_path(self) -> Optional[Path]:
        return self.service.current_path

    @property
    def is_slideshow_active(self) -> bool:
        return self._is_slideshow

    def start_slideshow(self):
        if not self._is_slideshow:
            self.service.start_slideshow()

    def stop_slideshow(self):
        if self._is_slideshow:
            self.service.stop_slideshow()

    def toggle_info_sidebar(self):
        self._on_info_toggled()

    def toggle_edit_sidebar(self):
        new_state = self.edit_sidebar.isHidden()
        self.toolbar.is_edit_mode = new_state
        self.toolbar.btn_edit.setChecked(new_state)
        self._on_edit_toggled(new_state)

    def open_path(self, path: Path):
        self.service.open_path(path)
        self.stack.setCurrentIndex(1)
        self.gif_toolbar_container.setVisible(
            path.suffix.lower() == ".gif" if path else False
        )

    # ------------------------------------------------------------------
    # Editor Toggles & Handlers
    # ------------------------------------------------------------------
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
            self.service.engine.crop(crop_rect)
            self.canvas.set_mode(PhotoCanvas.MODE_VIEW)
            self.canvas.zoom_to_fit()

    def _on_cancel_crop(self):
        self.canvas.set_mode(PhotoCanvas.MODE_VIEW)

    # ------------------------------------------------------------------
    # File Operations
    # ------------------------------------------------------------------
    def _on_save_clicked(self):
        """Save butonu toolbar'dan kaldırıldı (şu an işlevsiz)."""
        pass

    def prompt_open_file(self):
        self.home_view._on_open_file_clicked()

    def prompt_open_folder(self):
        self.home_view._on_open_folder_clicked()

    def _on_save_as_clicked(self):
        if not self.service.has_image:
            return
        initial_dir = str(self.service.engine.filepath) if self.service.engine.filepath else ""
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
                self, title, initial_dir, filters
            )
        except Exception:
            from PySide6.QtWidgets import QFileDialog
            path, _filter = QFileDialog.getSaveFileName(
                self, title, initial_dir, filters
            )
        if path:
            self.service.engine.save(Path(path))

    def _on_delete_clicked(self):
        if not self.service.current_path:
            return
        target = self.service.current_path
        from src.vitre_ui import VitreMessageBox
        ret = VitreMessageBox.question(
            self,
            _("Delete Image"),
            _("Are you sure you want to move '{name}' to trash?").format(name=target.name),
            VitreMessageBox.Yes | VitreMessageBox.No,
        )
        if ret == VitreMessageBox.Yes:
            deleted = False
            # 1. Try send2trash (cross-platform trash)
            try:
                import send2trash
                send2trash.send2trash(str(target))
                deleted = True
            except Exception:
                pass
            # 2. Windows fallback: Shell32 SHFileOperation to Recycle Bin
            if not deleted and hasattr(target, "drive") or True:
                try:
                    import ctypes
                    from ctypes import wintypes
                    # FO_DELETE with FOF_ALLOWUNDO sends to Recycle Bin
                    shell32 = ctypes.windll.shell32
                    class SHFILEOPSTRUCTW(ctypes.Structure):
                        _fields_ = [
                            ("hwnd", wintypes.HWND),
                            ("wFunc", wintypes.UINT),
                            ("pFrom", wintypes.LPCWSTR),
                            ("pTo", wintypes.LPCWSTR),
                            ("fFlags", ctypes.c_uint),
                            ("fAnyOperationsAborted", wintypes.BOOL),
                            ("hNameMappings", wintypes.LPVOID),
                            ("lpszProgressTitle", wintypes.LPCWSTR),
                        ]
                    FO_DELETE = 0x0003
                    FOF_ALLOWUNDO = 0x0040
                    FOF_NOCONFIRMATION = 0x0010
                    FOF_SILENT = 0x0004
                    op = SHFILEOPSTRUCTW()
                    op.hwnd = 0
                    op.wFunc = FO_DELETE
                    op.pFrom = str(target) + "\0"
                    op.pTo = None
                    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
                    res = shell32.SHFileOperationW(ctypes.byref(op))
                    if res == 0 and not op.fAnyOperationsAborted:
                        deleted = True
                except Exception:
                    pass
            # 3. Last resort: permanent delete (should not happen normally)
            if not deleted:
                try:
                    target.unlink()
                    deleted = True
                except Exception as e:
                    VitreMessageBox.warning(self, _("Error"), str(e))
                    return
            self.service.recent_manager.remove_recent(target)
            self.service.loader.rescan()

    def _set_as_wallpaper(self, img_path: Path):
        try:
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            wallpaper_service.set_wallpaper(str(img_path))
            from src.vitre_ui import VitreMessageBox
            VitreMessageBox.information(
                self, _("Wallpaper"), _("Desktop wallpaper updated successfully.")
            )
        except Exception:
            import subprocess
            try:
                subprocess.Popen(["swaybg", "-i", str(img_path), "-m", "fill"])
            except Exception:
                pass

    def _open_containing_folder(self, img_path: Path):
        import subprocess
        import sys
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{img_path}"])
        else:
            subprocess.Popen(["vitre-files", str(img_path.parent)])

    # ------------------------------------------------------------------
    # Placeholder actions (Print / Share - Vitre UI diyalogları ile sonra bağlanacak)
    # ------------------------------------------------------------------
    def _on_print_clicked(self):
        """Yazdır işlevi henüz uygulanmamış (Vitre UI sistem diyalogu ile bağlanacak)."""
        pass

    def _on_share_clicked(self):
        """Paylaş işlevi henüz uygulanmamış (Vitre UI sistem diyalogu ile bağlanacak)."""
        pass

    # ------------------------------------------------------------------
    # Slideshow
    # ------------------------------------------------------------------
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
            self.service.start_slideshow()
        else:
            if parent_win:
                parent_win.showNormal()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(True)
            self.filmstrip.setVisible(True)
            self.service.stop_slideshow()

    def _toggle_fullscreen(self):
        parent_win = self.window()
        if parent_win:
            if parent_win.isFullScreen():
                # Exit fullscreen
                parent_win.setWindowState(Qt.WindowNoState)
                parent_win.showNormal()
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(True)
                self.toolbar.btn_fullscreen.set_icon_name("maximize")
                # Restore frosted shadow margins
                parent_win._frosted_shadows = True
                parent_win._frosted_apply_margin()
                self.main_layout.setContentsMargins(
                    PHOTO_SPACING_XL, PHOTO_SPACING_LG, PHOTO_SPACING_XL, PHOTO_SPACING_LG
                )
            else:
                # Enter fullscreen
                parent_win._frosted_shadows = False
                parent_win._frosted_apply_margin()
                parent_win.setWindowState(Qt.WindowFullScreen)
                if hasattr(parent_win, "titlebar"):
                    parent_win.titlebar.setVisible(False)
                self.toolbar.btn_fullscreen.set_icon_name("exit-fullscreen")
                self.main_layout.setContentsMargins(0, 0, 0, 0)

    def retranslate_ui(self):
        self.home_view.retranslate_ui()
        self.toolbar.retranslate_ui()
        self.gif_toolbar.retranslate_ui()
        self.title_changed.emit(_("Photos"), "")

    # Drag and Drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            path = Path(urls[0].toLocalFile())
            self.open_path(path)


def create_photos_widget(
    initial_path: Optional[Path] = None, theme=None
) -> PhotosContentWidget:
    """Factory function to instantiate embedded Vitre Photos widget."""
    return PhotosContentWidget(initial_path=initial_path, theme=theme)


__all__ = ["PhotosContentWidget", "create_photos_widget"]
