# -*- coding: utf-8 -*-
"""
Vitre Notepad - Main Window
Standalone desktop window for Vitre Notepad powered by standard Vitre UI.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut, QCloseEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow, VitreBadge
from src.vitre_notepad.core.constants import APP_ID, APP_TITLE, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
from src.vitre_notepad.views.main_view import NotepadMainView, NotepadContentWidget


class VitreNotepadWindow(VitreWindow):
    """
    Standalone desktop window for Vitre Notepad powered by standard Vitre UI.
    """
    def __init__(self, initial_path: Optional[Path] = None, as_admin: Optional[bool] = None, parent=None):
        super().__init__(
            title=_("Notepad"),
            app_id=APP_ID,
            icon="notepad",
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
        self._init_ui(initial_path)
        self._setup_shortcuts()

    def _init_ui(self, initial_path: Optional[Path]):
        self.content_widget = NotepadMainView(initial_path=initial_path, parent=self)
        self.content_widget.title_changed.connect(self._on_title_changed)
        if self.content_widget.current_page:
            cp = self.content_widget.current_page
            self._on_title_changed(APP_TITLE, cp.get_display_title(), cp.is_modified)
        self.set_content_widget(self.content_widget)

        # Attach tab bar directly to header bar (center slot)
        self.content_widget.attach_to_titlebar(self.header_bar)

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
        QShortcut(QKeySequence("Ctrl+T"), self, cw.new_tab)
        QShortcut(QKeySequence("Ctrl+W"), self, cw.close_tab)
        QShortcut(QKeySequence("Ctrl+Tab"), self, cw.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, cw.prev_tab)
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, cw.next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, cw.prev_tab)

        # File & Edit shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self, cw.new_tab)
        QShortcut(QKeySequence("Ctrl+O"), self, cw.prompt_open_file)
        QShortcut(QKeySequence("Ctrl+S"), self, cw.save_file)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, cw.save_file_as)
        QShortcut(QKeySequence("Ctrl+F"), self, cw.show_find_bar)
        QShortcut(QKeySequence("Ctrl+H"), self, cw.show_replace_bar)
        QShortcut(QKeySequence("Ctrl+G"), self, lambda: cw.current_page.editor.prompt_goto_line() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+K"), self, lambda: cw.current_page.editor.prompt_insert_link() if cw.current_page else None)

        # Formatting
        QShortcut(
            QKeySequence("Ctrl+B"),
            self,
            lambda: cw.current_page.editor.set_bold(not cw.toolbar.btn_bold.isChecked()) if cw.current_page else None
        )
        QShortcut(
            QKeySequence("Ctrl+I"),
            self,
            lambda: cw.current_page.editor.set_italic(not cw.toolbar.btn_italic.isChecked()) if cw.current_page else None
        )
        QShortcut(
            QKeySequence("Ctrl+U"),
            self,
            lambda: cw.current_page.editor.set_underline(not cw.toolbar.btn_underline.isChecked()) if cw.current_page else None
        )

        # Zoom
        QShortcut(QKeySequence("Ctrl+="), self, lambda: cw.current_page.editor.zoom_in() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl++"), self, lambda: cw.current_page.editor.zoom_in() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: cw.current_page.editor.zoom_out() if cw.current_page else None)
        QShortcut(QKeySequence("Ctrl+0"), self, lambda: cw.current_page.editor.zoom_reset() if cw.current_page else None)
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)

    def _on_title_changed(self, app_title: str, file_name: str, is_modified: bool):
        mod_prefix = "* " if is_modified else ""
        admin_suffix = f"  [{_('Administrator')}]" if getattr(self, "is_admin", False) else ""
        if file_name:
            self.setWindowTitle(f"{mod_prefix}{file_name} - {app_title}{admin_suffix} - Artan Linux")
        else:
            self.setWindowTitle(f"{app_title}{admin_suffix} - Artan Linux")

    def retranslate_ui(self, *args):
        super().retranslate_ui(*args)
        if hasattr(self, "admin_badge") and self.admin_badge:
            self.admin_badge.setText(_("Administrator"))
        if hasattr(self, "content_widget") and self.content_widget:
            if hasattr(self.content_widget, "retranslate_ui"):
                self.content_widget.retranslate_ui()

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.header_bar.setVisible(True)
        else:
            self.showFullScreen()
            self.header_bar.setVisible(False)

    def closeEvent(self, event: QCloseEvent):
        if hasattr(self, "content_widget") and self.content_widget._confirm_save_if_modified():
            super().closeEvent(event)
        else:
            event.ignore()


def create_notepad_widget(initial_path: Optional[Path] = None, theme=None, as_admin: Optional[bool] = None) -> NotepadMainView:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return NotepadMainView(initial_path=initial_path, theme=theme, as_admin=as_admin)


__all__ = [
    "VitreNotepadWindow",
    "NotepadContentWidget",
    "NotepadMainView",
    "create_notepad_widget",
]
