# -*- coding: utf-8 -*-
import os
import sys
"""
Vitre Files - Main Window (VitreFilesWindow)
Standalone desktop window for Vitre Files powered by standard Vitre UI (VitreWindow).
Features:
- Native frosted glass acrylic surface with Wayland compositor blur
- Integrated tabs in VitreHeaderBar (matching Vitre Terminal architecture)
- Multi-tab file browsing and inline settings view (Ctrl+,)
- Factory create_files_widget() for in-shell embedded execution
- Administrator mode badge indicator in header bar
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow
from src.vitre_ui.controls.badge import VitreBadge
from src.vitre_files.core.constants import (
    APP_ID, APP_TITLE, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_files.views.main_view import FilesMainView, FilesContentWidget


class VitreFilesWindow(VitreWindow):
    """
    Standalone application window for Vitre Files powered by standard Vitre UI.
    Directly integrates tabs into the header bar title area.
    Displays an Administrator badge when launched with elevated privileges.
    """

    def __init__(
        self,
        initial_path: Optional[Path] = None,
        as_admin: Optional[bool] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(
            title=_("Files"),
            app_id=APP_ID,
            icon="folder",
            show_title=False,
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            parent=parent
        )
        self.setAcceptDrops(True)

        if as_admin is not None:
            self.is_admin = bool(as_admin)
        else:
            try:
                from src.vitre_shell.services.auth_service import is_running_as_admin
                self.is_admin = bool(is_running_as_admin())
            except ImportError:
                import os, sys
                if sys.platform.startswith("win"):
                    try:
                        import ctypes
                        self.is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin() != 0)
                    except Exception:
                        self.is_admin = False
                else:
                    self.is_admin = bool(os.geteuid() == 0 if hasattr(os, "geteuid") else False)

        self.admin_badge: Optional[VitreBadge] = None
        try:
            from src.vitre_shell.services.cursor_service import install_global_cursor_filter
            install_global_cursor_filter()
        except Exception:
            pass
        self._init_ui(initial_path)
        self._setup_shortcuts()

    def _init_ui(self, initial_path: Optional[Path]):
        # Main content view
        self.content_widget = FilesMainView(initial_path=initial_path, theme=self._palette, parent=self)
        self.content_widget.path_changed.connect(self._on_path_changed)
        self.set_content_widget(self.content_widget)

        # Mount tab_bar directly into the header bar center slot (matching Vitre Terminal)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.header_bar.setCursor(Qt.CursorShape.ArrowCursor)
        self.tab_bar = self.content_widget.tab_bar
        self.content_widget.root_layout.removeWidget(self.tab_bar)
        self.tab_bar.set_window_handler(self.header_bar)
        self.header_bar.set_center_widget(self.tab_bar)

        self.content_widget.settings_opened.connect(lambda: self.header_bar.set_center_widget(None))
        self.content_widget.settings_closed.connect(lambda: self.header_bar.set_center_widget(self.tab_bar))

        # Administrator mode badge in header bar left container
        if self.is_admin:
            self.admin_badge = VitreBadge(
                text=_("Administrator"),
                variant="danger",
                dot=True,
                parent=self.header_bar
            )
            self.admin_badge.setObjectName("headerAdminBadge")
            self.header_bar.left_layout.addWidget(self.admin_badge, 0, Qt.AlignVCenter)

    def _setup_shortcuts(self):
        cw = self.content_widget

        # Tabs shortcuts
        QShortcut(QKeySequence("Ctrl+T"), self, lambda: cw.create_tab())
        QShortcut(QKeySequence("Ctrl+W"), self, lambda: cw.close_tab(cw._active_tab_id) if cw._active_tab_id else None)
        QShortcut(QKeySequence("Ctrl+Tab"), self, cw.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, cw.prev_tab)

        # Settings shortcut
        QShortcut(QKeySequence("Ctrl+,"), self, cw.toggle_settings)

        # Fullscreen shortcut
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def elevate_to_admin(self):
        """Dynamically elevates this window to administrator mode in-place."""
        self.is_admin = True
        os.environ["VITRE_ADMIN"] = "1"
        os.environ["ARTAN_ADMIN"] = "1"
        if not getattr(self, "admin_badge", None) and hasattr(self, "header_bar"):
            self.admin_badge = VitreBadge(
                text=_("Administrator"),
                variant="danger",
                dot=True,
                parent=self.header_bar
            )
            self.admin_badge.setObjectName("headerAdminBadge")
            self.header_bar.left_layout.addWidget(self.admin_badge, 0, Qt.AlignVCenter)
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.is_admin = True
            cur_p = self.content_widget.service.current_path if self.content_widget.service else Path.home()
            self._on_path_changed(cur_p)

    def _on_path_changed(self, path: Path):
        try:
            from src.vitre_files.core.services import get_standard_folder_display_name
            disp_name = get_standard_folder_display_name(path)
            title = f"{disp_name} - {_('Files')}"
        except Exception:
            title = f"{path.name or str(path)} - {_('Files')}"

        if getattr(self, "is_admin", False):
            title += f"  [{_('Administrator')}]"
        self.set_title(title)

    def retranslate_ui(self, *args):
        super().retranslate_ui(*args)
        if hasattr(self, "admin_badge") and self.admin_badge:
            self.admin_badge.setText(_("Administrator"))
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()

    def apply_palette(self, palette):
        super().apply_palette(palette)
        # Harmonize header bar background seamlessly with the toolbar/buttons area
        top_radius = "0px" if getattr(self, "_is_maximized", False) else "12px"
        border_col = getattr(palette, "border_header", "rgba(255, 255, 255, 0.08)")
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.setStyleSheet(f"""
                QFrame#vitreHeaderBar {{
                    background: transparent;
                    border-bottom: 1px solid {border_col};
                    border-top-left-radius: {top_radius};
                    border-top-right-radius: {top_radius};
                }}
                QLabel#headerTitleLabel {{
                    color: {palette.text_primary};
                    font-size: 13px;
                    font-weight: 600;
                    letter-spacing: 0.2px;
                }}
            """)
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.apply_palette(palette)

    def contextMenuEvent(self, event):
        if hasattr(self, "content_widget"):
            if getattr(self.content_widget, "is_settings_open", lambda: False)():
                event.accept()
                return
            if hasattr(self.content_widget, "show_context_menu"):
                gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
                self.content_widget.show_context_menu(gp)
                event.accept()
                return
        super().contextMenuEvent(event)


def create_files_widget(initial_path: Optional[Path] = None, theme=None) -> FilesContentWidget:
    """Factory function to instantiate embedded Vitre Files widget for Vitre DE."""
    return FilesContentWidget(initial_path=initial_path, theme=theme)


__all__ = [
    "VitreFilesWindow",
    "create_files_widget",
]
