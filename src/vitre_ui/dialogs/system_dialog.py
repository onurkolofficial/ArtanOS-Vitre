# -*- coding: utf-8 -*-
"""
Vitre UI - System Dialogs Framework (VitreSystemDialog & VitreSystemDialogs)
Unified base and centralized facade for all desktop environment system dialogs:
- Delete Confirmation Dialog (VitreDeleteConfirmDialog)
- Administrative Authentication / Privilege Elevation Dialog (VitreAdminAuthDialog)
- Open With / Application Chooser Dialog (VitreOpenWithDialog)
- File Open / Save / Directory Picker Dialog (VitreFileDialog)
"""

from __future__ import annotations
import os
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple, Union, Callable

from PySide6.QtWidgets import (
    QDialog, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QApplication, QLabel
)
from PySide6.QtCore import (
    Qt, QSize, QRect, QPoint, Property, QPropertyAnimation, QEasingCurve, QEvent
)
from PySide6.QtGui import (
    QCursor, QFont, QPainter, QColor, QPen, QBrush, QMouseEvent, QKeyEvent
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, theme as current_theme
from src.vitre_ui.surfaces.backdrop import VitreBackdrop
from src.vitre_ui.dialogs.dialog import VitreDialog


def is_desktop_surface(widget: Optional[QWidget]) -> bool:
    """Returns True if the widget is a system Desktop surface."""
    if not widget:
        return False
    return (
        getattr(widget, "objectName", lambda: "")() == "desktop"
        or hasattr(widget, "window_manager")
        or hasattr(widget, "shortcuts")
        or hasattr(widget, "push_shell_overlay")
    )


def resolve_dialog_host(parent: Optional[QWidget] = None) -> Optional[QWidget]:
    """
    Resolves the appropriate host window or surface for a Vitre system dialog:
    - Prioritizes the system Desktop surface so the dialog can span the whole screen
      with full-screen blurred backdrop and Arvit overlay elevation (Image 2 style).
    - If parent is Desktop or inside Desktop, returns Desktop.
    - If Desktop is present in topLevelWidgets, returns Desktop.
    - If running standalone (outside desktop shell), falls back to parent window.
    """
    # 1. Desktop in parent hierarchy
    curr = parent
    while curr:
        if is_desktop_surface(curr):
            return curr
        curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

    # 2. Fallback to top-level app window when parent is provided
    if parent:
        p_win = parent.window() if hasattr(parent, "window") else parent
        if p_win and hasattr(p_win, "isWindow") and p_win.isWindow():
            return p_win
        return p_win or parent

    # 3. Desktop in topLevelWidgets (Vitre Shell environment) when no parent provided
    if QApplication.instance():
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and is_desktop_surface(w):
                return w

    return None


class VitreSystemDialog(VitreDialog):
    """
    Universal base class for Vitre system dialogs.
    Guarantees:
    - Fullscreen/desktop blurred acrylic backdrop (VitreBackdrop) matching Image 2 reference.
    - Centered frosted-glass acrylic card without window titlebar.
    - Wayland z-order safety: uses Arvit push_shell_overlay / SubWindow when hosted on Desktop.
    - Smooth fade-in and theme reactivity.
    - Keyboard (Escape) and backdrop dismissability.
    - Preserves isinstance(dlg, VitreDialog) compatibility for tests.
    """

    def __init__(
        self,
        title: str = "",
        icon_name: str = "app",
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        dismiss_on_backdrop: bool = True,
        **kwargs,
    ):
        target_host = resolve_dialog_host(parent)
        # Directly initialize QDialog and VitreElementMixin to prevent VitreDialogTitleBar creation
        QDialog.__init__(self, target_host)
        self.init_element(id or kwargs.pop("id", "system_dialog"))
        self._target_host = target_host
        self._target_parent = target_host
        self._caller_parent = parent
        self._dismiss_on_backdrop_click = dismiss_on_backdrop
        self._overlay_id = f"vitre-sys-dlg-{self._id or id or id(self)}"
        self.icon_name = icon_name
        self.title_text = title
        win_title = f"[Vitre System Dialog] {title}" if title else "[Vitre System Dialog]"
        self.setWindowTitle(win_title)
        self.setObjectName("vitre_system_dialog")
        self.setProperty("_q_waylandAppId", "vitre-system-dialog")

        # Theme resolution fallback
        if theme is not None:
            self.theme = theme
        elif target_host is not None and getattr(target_host, "theme", None) is not None:
            self.theme = target_host.theme
        elif parent is not None and getattr(parent, "theme", None) is not None:
            self.theme = parent.theme
        else:
            try:
                from src.vitre_shell.core.theme import Theme
                from src.vitre_shell.core.config import config
                self.theme = Theme(config)
            except Exception:
                self.theme = VitreTheme.current()

        # Window flags: ALWAYS use Dialog with WindowStaysOnTopHint and FramelessWindowHint.
        # This guarantees an independent toplevel Wayland surface that Arvit elevates to layer_top,
        # placing it strictly above all application windows and desktop surfaces.
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        if self._target_host is not None:
            try:
                self._target_host.installEventFilter(self)
            except Exception:
                pass

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setModal(True)

        self._backdrop_opacity = 0.0
        self._anim = None
        self._blurred_pixmap = None
        self._parent_container = None
        self._is_active = True
        self.card = None

        # Standard outer centering layout for the floating card
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setAlignment(Qt.AlignCenter)

    def get_backdrop_opacity(self) -> float:
        return self._backdrop_opacity

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _sync_geometry(self):
        """Aligns lightbox dimensions with host surface or full display screen."""
        if is_desktop_surface(self._target_host) and self._target_host.isVisible():
            self.setGeometry(self._target_host.rect())
            return

        screen = None
        if self._caller_parent:
            try:
                screen = self._caller_parent.screen()
            except Exception:
                pass
        if not screen and self._target_host:
            try:
                screen = self._target_host.screen()
            except Exception:
                pass
        if not screen and QApplication.instance():
            screen = (
                QApplication.screenAt(QCursor.pos())
                or QApplication.primaryScreen()
            )

        if screen:
            self.setGeometry(screen.geometry())
        else:
            self.setGeometry(0, 0, 1920, 1080)

    def _capture_blurred_backdrop(self):
        """Captures and caches blurred wallpaper pixmap for backdrop painting."""
        self._blurred_pixmap = VitreBackdrop.get_blurred_pixmap(
            target_size=self.size(),
            desktop=self._target_host if is_desktop_surface(self._target_host) else None,
            target_parent=self._target_host,
        )

    def showEvent(self, event):
        self._sync_geometry()
        self._capture_blurred_backdrop()
        QDialog.showEvent(self, event)

        if self.windowHandle():
            try:
                self.windowHandle().setProperty("_q_waylandAppId", "vitre-system-dialog")
            except Exception:
                pass

        # Smooth backdrop fade-in animation
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
        self._anim.setDuration(160)
        self._anim.setStartValue(self._backdrop_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

        self.raise_()
        self.setFocus()
        if hasattr(self, "activateWindow"):
            self.activateWindow()

        # If hosted inside Desktop, ask Arvit to push shell overlay
        if self._target_host is not None and hasattr(self._target_host, "push_shell_overlay"):
            try:
                from src.vitre_shell.main import OVERLAY_MENU
                self._target_host.push_shell_overlay(self._overlay_id, OVERLAY_MENU)
            except Exception:
                pass

    def done(self, r):
        if self._target_host is not None and hasattr(self._target_host, "release_shell_overlay"):
            try:
                self._target_host.release_shell_overlay(self._overlay_id)
            except Exception:
                pass
        try:
            if self._target_host:
                self._target_host.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def hideEvent(self, event):
        if self._target_host is not None and hasattr(self._target_host, "release_shell_overlay"):
            try:
                self._target_host.release_shell_overlay(self._overlay_id)
            except Exception:
                pass
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._capture_blurred_backdrop()

    def eventFilter(self, watched, event):
        if watched == self._target_host:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_geometry()
                self._capture_blurred_backdrop()
                self.raise_()
                self.update()
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if hasattr(self, "card") and self.card and self.card.isVisible():
                if not self.card.geometry().contains(pos):
                    if self._dismiss_on_backdrop_click:
                        self.reject()
                        event.accept()
                        return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setOpacity(self._backdrop_opacity)

        VitreBackdrop.paint_backdrop(
            painter=painter,
            rect=self.rect(),
            theme=self.theme,
            target_parent=self._target_host,
            blurred_pixmap=self._blurred_pixmap,
        )
        painter.end()


class VitreSystemDialogs:
    """
    Unified access point and helper facade for all Vitre Desktop Environment system dialogs:
    - Delete Confirmation (VitreDeleteConfirmDialog)
    - Admin Privilege Elevation / Auth (VitreAdminAuthDialog)
    - Open With / App Chooser (VitreOpenWithDialog)
    - File Open / Save / Folder Picker (VitreFileDialog)
    """

    @classmethod
    def confirm_delete(
        cls,
        files: List,
        parent: Optional[QWidget] = None,
        permanent: bool = False,
        is_desktop: bool = False,
    ) -> bool:
        """Shows frosted glass delete confirmation dialog."""
        from src.vitre_ui.dialogs.dialog_auth import DeleteConfirmDialog
        return DeleteConfirmDialog.confirm_delete(files, parent=parent, permanent=permanent, is_desktop=is_desktop)

    @classmethod
    def request_admin_auth(
        cls,
        parent: Optional[QWidget] = None,
        action_text: str = "",
        username: Optional[str] = None,
    ) -> bool:
        """Shows frosted glass admin authentication dialog. Returns True if verified."""
        from src.vitre_ui.dialogs.dialog_auth import AdminAuthDialog
        return AdminAuthDialog.request_auth(parent=parent, action_text=action_text, username=username)

    @classmethod
    def open_with(
        cls,
        path: Union[Path, str],
        parent: Optional[QWidget] = None,
        bridge=None,
    ) -> bool:
        """Shows frosted glass Open With dialog and launches selected app."""
        from src.vitre_ui.dialogs.open_with import OpenWithDialog
        return OpenWithDialog.choose_and_open(path, parent=parent, bridge=bridge)

    @classmethod
    def open_file(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = "",
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getOpenFileName."""
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        return VitreFileDialog.getOpenFileName(parent=parent, title=title, directory=directory, filter_str=filter_str)

    @classmethod
    def save_file(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = "",
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getSaveFileName."""
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        return VitreFileDialog.getSaveFileName(parent=parent, title=title, directory=directory, filter_str=filter_str)

    @classmethod
    def select_folder(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
    ) -> str:
        """Convenience method matching QFileDialog.getExistingDirectory."""
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        return VitreFileDialog.getExistingDirectory(parent=parent, title=title, directory=directory)

    @classmethod
    def open_files(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = "",
    ) -> Tuple[List[str], str]:
        """Convenience method matching QFileDialog.getOpenFileNames."""
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        return VitreFileDialog.getOpenFileNames(parent=parent, title=title, directory=directory, filter_str=filter_str)

    # Standard QFileDialog method name compatibility aliases
    getOpenFileName = open_file
    getOpenFileNames = open_files
    getSaveFileName = save_file
    getExistingDirectory = select_folder


__all__ = [
    "resolve_dialog_host",
    "VitreSystemDialog",
    "VitreSystemDialogs",
]

