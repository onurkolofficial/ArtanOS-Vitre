"""
Vitre Shell Window Manager
Central management of embedded in-process desktop windows with multi-instance support.
"""

import uuid
from typing import Dict, Optional, List, Callable, Union
from PySide6.QtCore import QObject, Signal, QSize, QPoint, QRect
from PySide6.QtWidgets import QWidget

from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState

# Applications that are restricted to a single window instance (Settings and Store)
SINGLE_INSTANCE_APPS = {"vitre-settings", "vitre-store"}


class VitreWindowManager(QObject):
    """
    Manages opening, stacking, maximizing, minimizing, multi-instance lifecycle,
    and focusing embedded Artan Linux application windows on the Desktop.
    """
    window_opened = Signal(str, VitreWindowContainer)  # (app_id, container)
    window_closed = Signal(str)                         # (app_id)
    window_count_changed = Signal(str, int)             # (app_id, count)
    active_window_changed = Signal(object)              # (app_id or None)
    window_state_changed = Signal(str, object)          # (app_id, state)

    def __init__(self, desktop_widget: QWidget):
        super().__init__(desktop_widget)
        self.desktop = desktop_widget
        self.containers: List[VitreWindowContainer] = []
        self.windows: Dict[str, VitreWindowContainer] = {}
        self.active_window: Optional[VitreWindowContainer] = None
        self._instance_counter: int = 0

    def open_app(
        self,
        app_id: str,
        title: str,
        content_factory: Callable[[], QWidget],
        icon_name: str = "app",
        initial_size: QSize = QSize(960, 620),
        force_new: bool = False
    ) -> VitreWindowContainer:
        """
        Opens an application in the embedded window host.
        - Single-instance apps (Settings, Store): if already open -> restores & brings to front.
        - Multi-instance apps (Terminal, Files, etc.): creates a new window instance with staggered positioning.
        """
        existing_windows = self.get_windows_for_app(app_id)

        # Single-instance apps rule (Ayarlar ve Mağaza hariç diğerleri çoklu açılır)
        if not force_new and app_id in SINGLE_INSTANCE_APPS and existing_windows:
            container = existing_windows[-1]
            if container.window_state == WindowState.MINIMIZED:
                container.show()
                container.restore()
            self.activate_window(container)
            return container

        # Calculate staggered initial position
        count = len(self.containers)
        offset_x = 80 + (count % 8) * 36
        offset_y = 60 + (count % 8) * 30

        self._instance_counter += 1
        instance_id = f"{app_id}_{self._instance_counter}"

        container = VitreWindowContainer(
            app_id=app_id,
            title=title,
            icon_name=icon_name,
            parent=self.desktop,
            initial_size=initial_size,
            theme=getattr(self.desktop, "theme", None)
        )
        container.instance_id = instance_id
        container.move(offset_x, offset_y)

        # Build content widget
        content_widget = content_factory()
        container.set_content_widget(content_widget)

        # Connect signals
        container.closed.connect(lambda: self._on_window_closed(container))
        container.activated.connect(lambda: self._on_window_activated(container))
        container.state_changed.connect(lambda state: self.window_state_changed.emit(app_id, state))

        self.containers.append(container)
        self.windows[instance_id] = container
        self.windows[app_id] = container  # For backward-compatible lookups

        container.show()
        self.activate_window(container)

        self.window_opened.emit(app_id, container)
        self.window_count_changed.emit(app_id, self.get_window_count_for_app(app_id))
        return container

    def activate_window(self, container: Union[VitreWindowContainer, QWidget], *args, animate: Optional[bool] = None):
        """Sets active focus to container or dialog, bringing both to front in correct order."""
        parent_container = getattr(container, "_parent_container", None)
        target_container = parent_container if parent_container else container

        if isinstance(target_container, VitreWindowContainer):
            if target_container.window_state == WindowState.MINIMIZED:
                target_container.restore_from_minimized(animate=animate)
            else:
                target_container.activate(animate=animate)

            for win in self.containers:
                if win != target_container:
                    win.set_active(False)

            self.active_window = target_container
            self.active_window_changed.emit(target_container.app_id)

            # Ensure child dialogs stay in front
            for dlg in getattr(target_container, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()):
                    dlg.show()
                    dlg.raise_()
                    dlg.update()
                    if getattr(dlg, "_is_modal", True) and hasattr(dlg, "activateWindow"):
                        dlg.activateWindow()

        # If a specific child dialog was the target, focus it directly
        if container != target_container and hasattr(container, "raise_"):
            container.raise_()
            if hasattr(container, "activateWindow"):
                container.activateWindow()

    def clear_active_focus(self):
        """Clears active focus from all windows when clicking desktop wallpaper or empty area."""
        for win in self.containers:
            win.set_active(False)
        self.active_window = None
        self.active_window_changed.emit(None)

    def minimize_app(self, target: Union[str, VitreWindowContainer], *args, animate: Optional[bool] = None):
        """Minimizes a specific container or the active window of an app."""
        if isinstance(target, VitreWindowContainer):
            target.minimize(animate=animate)
        else:
            wins = self.get_windows_for_app(str(target))
            if self.active_window in wins:
                self.active_window.minimize(animate=animate)
            elif wins:
                wins[-1].minimize(animate=animate)

        # Activate next available window
        visible_windows = [w for w in self.containers if w.window_state != WindowState.MINIMIZED]
        if visible_windows:
            self.activate_window(visible_windows[-1], animate=animate)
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
        Toggles or cycles application window(s) when clicking dock icon:
        - If 0 windows open: opens 1st window.
        - If 1 window open: minimizes if active, or restores/activates.
        - If 2+ windows open: cycles focus through all open windows of that app.
        """
        app_windows = self.get_windows_for_app(app_id)
        if not app_windows:
            self.open_app(app_id, title, content_factory, icon_name, initial_size)
            return

        if len(app_windows) == 1:
            container = app_windows[0]
            if container == self.active_window and container.window_state != WindowState.MINIMIZED:
                self.minimize_app(container)
            else:
                self.activate_window(container)
        else:
            # Multi-window: cycle focus through the windows
            if self.active_window in app_windows:
                idx = app_windows.index(self.active_window)
                next_win = app_windows[(idx + 1) % len(app_windows)]
                self.activate_window(next_win)
            else:
                # Find most recently active or visible window
                for win in reversed(app_windows):
                    if win.window_state != WindowState.MINIMIZED:
                        self.activate_window(win)
                        return
                self.activate_window(app_windows[-1])

    def close_app(self, app_id_or_instance_id: str):
        """Closes all matching windows for an app_id or a specific instance_id."""
        targets = [
            c for c in list(self.containers)
            if c.app_id == app_id_or_instance_id or getattr(c, "instance_id", "") == app_id_or_instance_id
        ]
        for c in targets:
            c.close_window()

    def _on_window_closed(self, container: VitreWindowContainer):
        app_id = container.app_id
        if container in self.containers:
            self.containers.remove(container)

        inst_id = getattr(container, "instance_id", None)
        if inst_id and inst_id in self.windows:
            del self.windows[inst_id]
        if app_id in self.windows and self.windows[app_id] == container:
            remaining = self.get_windows_for_app(app_id)
            if remaining:
                self.windows[app_id] = remaining[-1]
            else:
                del self.windows[app_id]

        if self.active_window == container:
            visible_windows = [w for w in self.containers if w.window_state != WindowState.MINIMIZED]
            if visible_windows:
                self.activate_window(visible_windows[-1])
            else:
                self.active_window = None
                self.active_window_changed.emit(None)

        self.window_closed.emit(app_id)
        self.window_count_changed.emit(app_id, self.get_window_count_for_app(app_id))

    def _on_window_activated(self, container: VitreWindowContainer):
        for win in self.containers:
            if win != container:
                win.set_active(False)
        self.active_window = container
        self.active_window_changed.emit(container.app_id)

    def get_safe_work_area(self) -> QRect:
        """Calculates safe work area for maximized windows."""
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

    def get_dock_app_rect(self, app_id: str) -> QRect:
        """Returns the geometry of the dock icon for app_id in desktop coordinates."""
        if self.desktop:
            dock = getattr(self.desktop, "dock", None)
            if dock and dock.isVisible():
                btn = getattr(dock, "app_buttons", {}).get(app_id)
                if not btn:
                    aid = (app_id or "").lower()
                    for b_id, b_widget in getattr(dock, "app_buttons", {}).items():
                        bid = (b_id or "").lower()
                        if (bid in aid or aid in bid or
                            ("terminal" in bid and "terminal" in aid) or
                            ("files" in bid and "files" in aid) or
                            ("settings" in bid and "settings" in aid) or
                            ("store" in bid and "store" in aid)):
                            btn = b_widget
                            break
                if btn and btn.isVisible():
                    p = btn.mapTo(self.desktop, QPoint(0, 0))
                    return QRect(p, btn.size())

                dock_p = dock.mapTo(self.desktop, QPoint(0, 0))
                center_x = dock_p.x() + dock.width() // 2
                center_y = dock_p.y() + dock.height() // 2
                return QRect(center_x - 24, center_y - 24, 48, 48)

            d_w = self.desktop.width() if self.desktop.width() > 0 else 1280
            d_h = self.desktop.height() if self.desktop.height() > 0 else 720
            return QRect(d_w // 2 - 24, d_h - 48, 48, 48)

        return QRect(640 - 24, 672, 48, 48)

    def update_theme(self, theme):
        """Propagates theme change to all embedded windows."""
        for container in self.containers:
            container.update_theme(theme)

    def get_windows_for_app(self, app_id: str) -> List[VitreWindowContainer]:
        """Returns all open window containers for the given app_id."""
        return [c for c in self.containers if c.app_id == app_id]

    def get_all_windows_and_dialogs_for_app(self, app_id: str) -> List[QWidget]:
        """Returns all open window containers and their visible child dialogs for the given app_id."""
        result = []
        containers = self.get_windows_for_app(app_id)
        for c in containers:
            result.append(c)
            for dlg in getattr(c, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()) and dlg not in result:
                    result.append(dlg)
        return result

    def get_window_count_for_app(self, app_id: str) -> int:
        """Returns the number of open window instances for the given app_id."""
        return len([c for c in self.containers if c.app_id == app_id])

    def get_app_window_counts(self) -> Dict[str, int]:
        """Returns a mapping of app_id to open window count."""
        counts: Dict[str, int] = {}
        for c in self.containers:
            counts[c.app_id] = counts.get(c.app_id, 0) + 1
        return counts

    def get_open_app_ids(self) -> List[str]:
        """Returns list of distinct app_ids that have at least one open window."""
        return list({c.app_id for c in self.containers})

    def is_app_open(self, app_id: str) -> bool:
        return any(c.app_id == app_id for c in self.containers)

    def get_app_window(self, app_id: str) -> Optional[VitreWindowContainer]:
        wins = self.get_windows_for_app(app_id)
        return wins[-1] if wins else None


__all__ = ["VitreWindowManager", "SINGLE_INSTANCE_APPS"]

