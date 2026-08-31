"""
Vitre Shell Window Manager
Central management of all embedded in-process desktop windows.
"""

from typing import Dict, Optional, List, Callable
from PySide6.QtCore import QObject, Signal, QSize, QPoint, QRect
from PySide6.QtWidgets import QWidget

from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState


class VitreWindowManager(QObject):
    """
    Manages opening, stacking, maximizing, minimizing, and focusing embedded
    Artan Linux application windows on the Desktop.
    """
    window_opened = Signal(str, VitreWindowContainer)  # (app_id, container)
    window_closed = Signal(str)                         # (app_id)
    active_window_changed = Signal(object)              # (app_id or None)
    window_state_changed = Signal(str, object)          # (app_id, state)

    def __init__(self, desktop_widget: QWidget):
        super().__init__(desktop_widget)
        self.desktop = desktop_widget
        self.windows: Dict[str, VitreWindowContainer] = {}
        self.active_window: Optional[VitreWindowContainer] = None

    def open_app(
        self,
        app_id: str,
        title: str,
        content_factory: Callable[[], QWidget],
        icon_name: str = "app",
        initial_size: QSize = QSize(960, 620)
    ) -> VitreWindowContainer:
        """
        Opens an application in the embedded window host.
        If already open: restores and brings it to front.
        """
        if app_id in self.windows:
            container = self.windows[app_id]
            if container.window_state == WindowState.MINIMIZED:
                container.show()
                container.restore()
            self.activate_window(container)
            return container

        # Calculate staggered initial position
        count = len(self.windows)
        offset_x = 80 + (count % 6) * 36
        offset_y = 60 + (count % 6) * 30

        container = VitreWindowContainer(
            app_id=app_id,
            title=title,
            icon_name=icon_name,
            parent=self.desktop,
            initial_size=initial_size,
            theme=getattr(self.desktop, "theme", None)
        )
        container.move(offset_x, offset_y)

        # Build content widget
        content_widget = content_factory()
        container.set_content_widget(content_widget)

        # Connect signals
        container.closed.connect(lambda: self._on_window_closed(app_id))
        container.activated.connect(lambda: self._on_window_activated(container))
        container.state_changed.connect(lambda state: self.window_state_changed.emit(app_id, state))

        self.windows[app_id] = container
        container.show()
        self.activate_window(container)

        self.window_opened.emit(app_id, container)
        return container

    def activate_window(self, container: VitreWindowContainer):
        """Sets active focus to container and de-activates other windows."""
        if container.window_state == WindowState.MINIMIZED:
            container.show()
            container.restore()

        for win in self.windows.values():
            if win != container:
                win.set_active(False)

        container.raise_()
        container.set_active(True)
        self.active_window = container
        self.active_window_changed.emit(container.app_id)

    def clear_active_focus(self):
        """Clears active focus from all windows when clicking desktop wallpaper or empty area."""
        for win in self.windows.values():
            win.set_active(False)
        self.active_window = None
        self.active_window_changed.emit(None)

    def minimize_app(self, app_id: str):
        if app_id in self.windows:
            self.windows[app_id].minimize()
            # Activate next available window
            visible_windows = [w for w in self.windows.values() if w.window_state != WindowState.MINIMIZED]
            if visible_windows:
                self.activate_window(visible_windows[-1])
            else:
                self.active_window = None
                self.active_window_changed.emit(None)

    def toggle_app(
        self,
        app_id: str,
        title: str,
        content_factory: Callable[[], QWidget],
        icon_name: str = "app",
        initial_size: QSize = QSize(960, 620)
    ):
        """
        Toggles application visibility (Clicking dock icon minimizes if active, or restores/opens).
        """
        if app_id in self.windows:
            container = self.windows[app_id]
            if container == self.active_window and container.window_state != WindowState.MINIMIZED:
                self.minimize_app(app_id)
            else:
                self.activate_window(container)
        else:
            self.open_app(app_id, title, content_factory, icon_name, initial_size)

    def close_app(self, app_id: str):
        if app_id in self.windows:
            self.windows[app_id].close_window()

    def _on_window_closed(self, app_id: str):
        if app_id in self.windows:
            del self.windows[app_id]
        if self.active_window and self.active_window.app_id == app_id:
            visible_windows = [w for w in self.windows.values() if w.window_state != WindowState.MINIMIZED]
            if visible_windows:
                self.activate_window(visible_windows[-1])
            else:
                self.active_window = None
                self.active_window_changed.emit(None)
        self.window_closed.emit(app_id)

    def _on_window_activated(self, container: VitreWindowContainer):
        for win in self.windows.values():
            if win != container:
                win.set_active(False)
        self.active_window = container
        self.active_window_changed.emit(container.app_id)

    def get_safe_work_area(self) -> QRect:
        """
        Calculates safe work area for maximized windows:
        - In Dual Mode (Top Panel present): starts 6px below top panel.
        - In Single Bottom Mode (No Top Panel): starts at y=0 (top edge).
        - Leaves room above Dock or Bottom Panel.
        """
        if not self.desktop:
            return QRect(0, 0, 1280, 720)

        d_w = self.desktop.width()
        d_h = self.desktop.height()

        top_panel = getattr(self.desktop, "top_panel", None)
        bottom_panel = getattr(self.desktop, "bottom_panel", None)
        dock = getattr(self.desktop, "dock", None)

        if top_panel and top_panel.isVisible():
            top_inset = top_panel.geometry().bottom() + 6
        elif hasattr(self.desktop, "top_panel_height") and self.desktop.top_panel_height > 0:
            top_inset = self.desktop.top_panel_height + 6
        else:
            top_inset = 0

        bottom_inset = 0
        if dock and dock.isVisible():
            bottom_inset = max(0, d_h - dock.geometry().top() + 6)
        elif bottom_panel and bottom_panel.isVisible():
            bottom_inset = max(0, d_h - bottom_panel.geometry().top() + 6)
        elif hasattr(self.desktop, "bottom_inset"):
            bottom_inset = getattr(self.desktop, "bottom_inset", 68)

        safe_h = max(200, d_h - top_inset - bottom_inset)
        return QRect(0, top_inset, d_w, safe_h)

    def update_theme(self, theme):
        """Propagates theme change to all embedded windows."""
        for container in self.windows.values():
            container.update_theme(theme)

    def get_open_app_ids(self) -> List[str]:
        return list(self.windows.keys())

    def is_app_open(self, app_id: str) -> bool:
        return app_id in self.windows

    def get_app_window(self, app_id: str) -> Optional[VitreWindowContainer]:
        return self.windows.get(app_id)


__all__ = ["VitreWindowManager"]
