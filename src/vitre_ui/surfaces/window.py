# -*- coding: utf-8 -*-
"""
Vitre UI - Standard Native Application Window (VitreWindow)
The flagship window class for all ArtanOS desktop applications.
Features:
- Integrated acrylic FrostedGlassMixin backdrop with compositor blur
- Frameless, translucent window handling
- Embedded VitreHeaderBar with app icon, title, slot area, and VitreWindowControls
- Native Wayland compositor dragging and edge resize handling
- Automatic language & theme change subscriptions
- One-line tabbed application support (enable_tabs)
"""

from typing import Optional, Union
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtWidgets import QMainWindow, QWidget, QSizePolicy
from PySide6.QtGui import QIcon, QPixmap, QCloseEvent, QMouseEvent

from src.vitre_shell.core.i18n import _
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_ui.surfaces.headerbar import VitreHeaderBar
from src.vitre_ui.surfaces.tabbar import VitreTabWidget
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.responsive import Breakpoint, VitreResponsiveMixin
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreColumn


class VitreWindow(VitreResponsiveMixin, FrostedGlassMixin, QMainWindow, VitreElementMixin):
    """
    Standard native top-level window for ArtanOS desktop applications.
    Inherits live frosted glass, blur shaders, custom titlebar mechanics, and
    responsive breakpoint tracking.
    """
    breakpoint_changed = Signal(str, str)  # (old_breakpoint, new_breakpoint)

    def __init__(
        self,
        title: str = "",
        app_id: str = "vitre-app",
        icon: str = "app",
        width: int = 900,
        height: int = 600,
        min_width: int = 360,
        min_height: int = 240,
        show_title: bool = True,
        maximizable: bool = True,
        resizable: bool = True,
        movable: bool = True,
        show_window_controls: bool = True,
        centered_on_screen: bool = False,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        if not self._id:
            self.setObjectName("vitreWindow")
        self.init_responsive()
        self.app_id = app_id
        self._app_title = title
        self._app_icon = icon
        self._show_title = show_title
        self._maximizable = bool(maximizable) and bool(resizable)
        self._resizable = bool(resizable)
        self._movable = bool(movable)
        self._show_window_controls = bool(show_window_controls)
        self._centered_on_screen = bool(centered_on_screen) or (app_id == "vitre-installer")

        self.setWindowTitle(f"{title} - ArtanOS" if title else "ArtanOS")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        if not self._resizable:
            self.setFixedSize(width, height)
        else:
            self.resize(width, height)
            self.setMinimumSize(min_width, min_height)

        self._child_dialogs = []
        self._init_window_scaffold()
        self.set_maximizable(self._maximizable)
        self.init_frosted_glass()

        # Language subscription
        try:
            from src.vitre_shell.core.i18n import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

        # Theme subscription
        try:
            VitreTheme.subscribe(self.apply_palette)
            self.apply_palette(VitreTheme.current())
        except Exception:
            pass

    def _init_window_scaffold(self):
        """Constructs base transparent central widget and embeds VitreHeaderBar."""
        self._central = QWidget(self)
        self._central.setObjectName("vitreCentralWidget")
        self._central.setStyleSheet("QWidget#vitreCentralWidget { background: transparent; }")
        super().setCentralWidget(self._central)

        self._root_layout = VitreColumn(self._central)
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._root_layout.setSpacing(0)

        # 1. Vitre Header Bar
        self.header_bar = VitreHeaderBar(
            window=self,
            title=self._app_title,
            icon_name=self._app_icon,
            show_title=self._show_title,
            movable=self._movable,
            show_controls=self._show_window_controls,
            parent=self._central
        )
        self._root_layout.addWidget(self.header_bar, 0)

        # Backward compatibility aliases
        self.titlebar = self.header_bar
        self.min_btn = self.header_bar.controls.btn_min
        self.max_btn = self.header_bar.controls.btn_max
        self.close_btn = self.header_bar.controls.btn_close

        # 2. Content Container Slot
        self._content_container = QWidget(self._central)
        self._content_container.setObjectName("vitreContentContainer")
        self._content_container.setStyleSheet("QWidget#vitreContentContainer { background: transparent; }")
        self._content_layout = VitreColumn(self._content_container)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(0)
        self._root_layout.addWidget(self._content_container, 1)

        self.tab_widget: Optional[VitreTabWidget] = None

    def set_content_widget(self, widget: QWidget):
        """Places the main application view into the content area below the header bar."""
        while self._content_layout.count():
            item = self._content_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        if widget:
            self._content_layout.addWidget(widget, 1)
            if getattr(self, "_resizable", True):
                cw_min_w = getattr(widget, "min_width", None) or widget.minimumWidth()
                cw_min_h = getattr(widget, "min_height", None) or widget.minimumHeight()
                if cw_min_w > 0 or cw_min_h > 0:
                    header_h = self.header_bar.sizeHint().height() if hasattr(self, "header_bar") else 38
                    cur_min_w = max(self.minimumWidth(), cw_min_w) if self.minimumWidth() > 0 else cw_min_w
                    cur_min_h = max(self.minimumHeight(), cw_min_h + header_h) if self.minimumHeight() > 0 else (cw_min_h + header_h)
                    self.setMinimumSize(cur_min_w, cur_min_h)

            # Check if content widget explicitly declares maximizable flag
            if hasattr(widget, "maximizable") or hasattr(widget, "is_maximizable"):
                cw_max = getattr(widget, "maximizable", True)
                if callable(getattr(widget, "is_maximizable", None)):
                    cw_max = widget.is_maximizable()
                self.set_maximizable(cw_max)

    def is_maximizable(self) -> bool:
        """Returns True if this window supports maximization."""
        return getattr(self, "_maximizable", True)

    def set_maximizable(self, maximizable: bool):
        """Enables or disables maximization for this window and updates window controls."""
        self._maximizable = bool(maximizable)
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.set_maximizable(self._maximizable)

    def enable_tabs(self, show_new_button: bool = True) -> VitreTabWidget:
        """
        Transforms the window into a tabbed document interface.
        Attaches the tab bar directly to the header bar and docks the stack to the content area.
        """
        self.tab_widget = VitreTabWidget(show_new_button=show_new_button, parent=self._content_container)
        self.tab_widget.attach_to_header_bar(self.header_bar)
        self.set_content_widget(self.tab_widget)
        return self.tab_widget

    def set_title(self, title: str):
        """Updates window title and header bar title label."""
        self._app_title = title
        self.header_bar.set_title(title)
        self.setWindowTitle(f"{title} - ArtanOS" if title else "ArtanOS")

    def set_title_visible(self, visible: bool):
        """Toggles header bar application title text visibility (useful for tabbed windows)."""
        self._show_title = bool(visible)
        if hasattr(self, "header_bar"):
            self.header_bar.set_title_visible(self._show_title)

    def is_title_visible(self) -> bool:
        """Returns True if the application title text label is visible."""
        return self._show_title

    def set_subtitle(self, subtitle: str):
        """Sets subtitle in header bar (e.g. current document or folder name)."""
        self.header_bar.set_subtitle(subtitle)

    def set_app_icon(self, icon: Union[str, QPixmap, QIcon]):
        """Sets the application icon in the header bar."""
        self._app_icon = icon
        self.header_bar.set_icon(icon)

    def start_window_drag(self, event: QMouseEvent):
        """Standard hook for child widgets or embedded tab bars to initiate window movement."""
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.mousePressEvent(event)

    def _toggle_maximize(self):
        """Toggles between maximized and restored window states."""
        if not self.is_maximizable():
            return
        FrostedGlassMixin._toggle_maximize(self)
        is_max = self._frosted_is_maximized()
        self.header_bar.set_maximized(is_max)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            enable_window_blur(self, self.app_id)
        except Exception:
            pass

    def apply_palette(self, palette: VitrePalette):
        """Applies theme palette to header bar, tab widget, content widget, and triggers backdrop repaint."""
        self._palette = palette
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.apply_palette(palette)
        if getattr(self, "tab_widget", None):
            self.tab_widget.tab_bar.apply_palette(palette)
        if hasattr(self, "_content_widget") and self._content_widget:
            if hasattr(self._content_widget, "apply_palette"):
                self._content_widget.apply_palette(palette)
        if hasattr(self, "_frosted_repaint"):
            self._frosted_repaint(full=True)

    def closeEvent(self, event: QCloseEvent):
        try:
            from src.vitre_shell.core.i18n import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        # Automatically persist window geometry to VitreApplication settings if available
        try:
            from src.vitre_ui.core.application import VitreApplication, WindowStateManager
            app = VitreApplication.instance()
            if app and hasattr(app, "settings") and app.settings:
                WindowStateManager.save_window(self, app.settings)
        except Exception:
            pass
        super().closeEvent(event)

    def register_child_dialog(self, dlg: QWidget, is_modal: bool = True):
        """Registers a child/modal dialog associated with this window."""
        if not hasattr(self, "_child_dialogs"):
            self._child_dialogs = []
        if dlg:
            setattr(dlg, "_is_modal", is_modal)
            setattr(dlg, "_parent_window", self)
            if dlg not in self._child_dialogs:
                self._child_dialogs.append(dlg)
                try:
                    dlg.destroyed.connect(lambda: self.unregister_child_dialog(dlg))
                except Exception:
                    pass
            dlg.raise_()
            if hasattr(dlg, "set_active"):
                dlg.set_active(getattr(self, "_frosted_active", True))

    def unregister_child_dialog(self, dlg: QWidget):
        """Unregisters a child dialog when closed."""
        if hasattr(self, "_child_dialogs") and dlg in self._child_dialogs:
            self._child_dialogs.remove(dlg)

    def get_modal_dialogs(self) -> list:
        """Returns all visible modal dialogs belonging to this window."""
        if not hasattr(self, "_child_dialogs"):
            return []
        return [d for d in self._child_dialogs if getattr(d, "_is_modal", True) and (d.isVisible() or not d.isHidden())]

    def _raise_child_dialogs(self):
        """Ensures all child dialogs remain on top of this window."""
        for dlg in list(getattr(self, "_child_dialogs", [])):
            if dlg and (dlg.isVisible() or not dlg.isHidden()):
                dlg.raise_()
                if hasattr(dlg, "activateWindow"):
                    dlg.activateWindow()

    def retranslate_ui(self, *args):
        """Retranslates header bar and controls."""
        self.header_bar.retranslate_ui()

    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        """Dispatched when window width crosses a responsive breakpoint threshold."""
        try:
            self.breakpoint_changed.emit(old_bp.value, new_bp.value)
        except Exception:
            pass


__all__ = ["VitreWindow"]
