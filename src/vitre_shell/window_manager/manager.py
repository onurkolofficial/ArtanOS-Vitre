"""
Vitre Shell Window Manager
Central management of embedded in-process desktop windows with multi-instance support.
"""

import uuid
import json
from pathlib import Path
from typing import Dict, Optional, List, Callable, Union
from PySide6.QtCore import QObject, Signal, QSize, QPoint, QRect, QEasingCurve, QTimer, QEvent
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState, WindowAnimationOverlay

# Applications that are restricted to a single window instance (Settings, Store, System Manager, Disk Manager, Package Installer, Quickstart)
SINGLE_INSTANCE_APPS = {"vitre-settings", "vitre-store", "vitre-sysman", "settings", "store", "sysman"}


class DragHoverActivationFilter(QObject):
    """
    Global event filter that monitors drag-and-drop operations across the desktop.
    When a drag hovers over a background window, it coordinates auto-raising
    and focusing with VitreWindowManager.
    """
    def __init__(self, window_manager: 'VitreWindowManager'):
        super().__init__(window_manager)
        self.wm = window_manager

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        et = event.type()
        if et in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
            container = self._find_container(watched)
            if container and not container.isHidden() and getattr(container, "window_state", None) != WindowState.MINIMIZED:
                self.wm.notify_drag_hover(container)
            else:
                self.wm.cancel_drag_hover()
            return False
        elif et in (QEvent.Type.Drop, QEvent.Type.DragLeave):
            if et == QEvent.Type.Drop:
                self.wm.cancel_drag_hover()
            return False
        return False

    def _find_container(self, obj: QObject) -> Optional[VitreWindowContainer]:
        if not isinstance(obj, QWidget):
            return None
        w = obj
        while w:
            if isinstance(w, VitreWindowContainer):
                return w
            w = w.parentWidget()
        return None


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
    workspace_changed = Signal(int)                     # (workspace_idx 0..3)

    def __init__(self, desktop_widget: QWidget):
        super().__init__(desktop_widget)
        self.desktop = desktop_widget
        self.containers: List[VitreWindowContainer] = []
        self._mru_containers: List[VitreWindowContainer] = []
        self.windows: Dict[str, VitreWindowContainer] = {}
        self.active_window: Optional[VitreWindowContainer] = None
        self._instance_counter: int = 0
        self.active_workspace: int = 0
        try:
            from src.vitre_shell.core.config import config
            self.active_workspace = int(config.get("workspaces.active", 0))
        except Exception:
            self.active_workspace = 0
        self._active_window_per_ws: Dict[int, Optional[VitreWindowContainer]] = {}

        # Drag-Hover Auto-Raise (Spring-Loaded Window Activation)
        self._drag_hover_timer = QTimer(self)
        self._drag_hover_timer.setSingleShot(True)
        self._drag_hover_timer.setInterval(380)
        self._drag_hover_target: Optional[VitreWindowContainer] = None
        self._drag_hover_timer.timeout.connect(self._on_drag_hover_timeout)

        self._drag_hover_filter = DragHoverActivationFilter(self)
        app = QApplication.instance()
        if app:
            app.installEventFilter(self._drag_hover_filter)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("shadows_changed", self._on_shadows_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.i18n import subscribe
            subscribe(self.retranslate_windows)
        except Exception:
            pass

    def notify_drag_hover(self, container: VitreWindowContainer):
        """Called when a file drag hovers over a window container or any of its children."""
        if not container or container == self.active_window:
            if self._drag_hover_target == container:
                self.cancel_drag_hover()
            return

        if self._drag_hover_target != container:
            self._drag_hover_target = container
            self._drag_hover_timer.stop()
            self._drag_hover_timer.start(380)

    def cancel_drag_hover(self, container: Optional[VitreWindowContainer] = None):
        """Cancels any pending drag hover activation."""
        if container is None or self._drag_hover_target == container:
            self._drag_hover_timer.stop()
            self._drag_hover_target = None

    def _on_drag_hover_timeout(self):
        """Timer callback to activate and raise the hovered window without interrupting the drag session."""
        target = self._drag_hover_target
        self._drag_hover_target = None
        if target and target in self.containers and not target.isHidden():
            if getattr(target, "window_state", None) != WindowState.MINIMIZED:
                self.activate_window(target, animate=False)

    def retranslate_windows(self, lang_code: Optional[str] = None):
        """Retranslates titles and titlebars of all open window containers on language change."""
        try:
            from src.vitre_shell.core.i18n import _
            app_titles = {
                "vitre-settings": lambda: f"{_('Vitre Settings')} - {_('Control Center')}",
                "vitre-terminal": lambda: _("Terminal"),
                "vitre-files": lambda: _("Files"),
                "vitre-store": lambda: _("Vitre Store"),
                "vitre-sysman": lambda: _("System Manager"),
                "vitre-diskman": lambda: _("Disk Manager"),
                "vitre-photos": lambda: _("Photos"),
                "vitre-notepad": lambda: _("Notepad"),
                "vitre-clock": lambda: _("Clock"),
                "vitre-camera": lambda: _("Camera"),
                "vitre-debinstaller": lambda: _("Package Installer"),
            }
            for container in list(self.containers):
                if container:
                    try:
                        title_factory = app_titles.get(container.app_id)
                        if title_factory:
                            container.set_title(title_factory())
                        if hasattr(container, "retranslate_ui"):
                            container.retranslate_ui()
                    except Exception:
                        pass
        except Exception:
            pass

    def _on_shadows_changed(self, enabled: bool):
        """Updates window drop shadow effects across all open window containers."""
        for container in list(self.containers):
            if container:
                try:
                    container.set_shadow_enabled(enabled)
                except Exception:
                    pass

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
          The `force_new` flag is ignored for these apps: a second window is never created.
        - Multi-instance apps (Terminal, Files, etc.): creates a new window instance with staggered positioning.
        """
        existing_windows = self.get_windows_for_app(app_id, workspace=self.active_workspace)

        # Single-instance apps rule (Ayarlar ve Mağaza: varsa o çalışma alanına geçilir ve odaklanır;
        # force_new bile verilse yeni pencere açılmaz)
        if app_id in SINGLE_INSTANCE_APPS:
            all_existing = self.get_windows_for_app(app_id)
            if all_existing:
                container = all_existing[-1]
                if getattr(container, "workspace", 0) != self.active_workspace:
                    self.set_workspace(getattr(container, "workspace", 0))
                if container.window_state == WindowState.MINIMIZED:
                    container.show()
                    container.restore()
                self.activate_window(container)
                return container

        # Calculate initial position
        # Single-instance apps (Ayarlar/Mağaza) → always centered in work area (deterministic)
        # Multi-instance (Terminal/Files) → staggered so new windows are visible
        is_single = app_id in SINGLE_INSTANCE_APPS
        if is_single:
            try:
                work_area = self.get_safe_work_area()
                cx = work_area.center().x() - initial_size.width() // 2
                cy = work_area.center().y() - initial_size.height() // 2
                # Clamp inside work area
                cx = max(work_area.x(), min(cx, work_area.right() - initial_size.width()))
                cy = max(work_area.y(), min(cy, work_area.bottom() - initial_size.height()))
                offset_x, offset_y = cx, cy
            except Exception:
                offset_x, offset_y = 80, 60
        else:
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
        container.workspace = self.active_workspace
        container._window_manager = self
        container.move(offset_x, offset_y)

        # Build content widget
        content_widget = content_factory()
        container.set_content_widget(content_widget)

        # Connect signals
        container.closed.connect(lambda: self._on_window_closed(container))
        container.activated.connect(lambda: self._on_window_activated(container))
        container.state_changed.connect(lambda state: (self.window_state_changed.emit(app_id, state), self.save_workspaces_state()))

        self.containers.append(container)
        self.windows[instance_id] = container
        self.windows[app_id] = container  # For backward-compatible lookups

        container.show()
        self.activate_window(container)

        self.window_opened.emit(app_id, container)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("window_opened", {"app_id": app_id, "container": container})
        except Exception:
            pass
        self.window_count_changed.emit(app_id, self.get_window_count_for_app(app_id))
        self.save_workspaces_state()
        return container

    def add_container(self, container: VitreWindowContainer):
        """Registers an externally created container into the window manager."""
        if container not in self.containers:
            container._window_manager = self
            container.workspace = getattr(container, "workspace", self.active_workspace)
            try:
                container.closed.connect(lambda: self._on_window_closed(container))
                container.activated.connect(lambda: self._on_window_activated(container))
            except Exception:
                pass
            self.containers.append(container)
            instance_id = getattr(container, "instance_id", container.app_id)
            self.windows[instance_id] = container
            self.windows[container.app_id] = container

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
            if target_container in self._mru_containers:
                self._mru_containers.remove(target_container)
            self._mru_containers.insert(0, target_container)
            self.active_window_changed.emit(target_container.app_id)

            # Ensure child dialogs stay in front and active
            for dlg in getattr(target_container, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()):
                    dlg.show()
                    dlg.raise_()
                    dlg.update()
                    if hasattr(dlg, "set_active"):
                        dlg.set_active(True)
                    if hasattr(dlg, "activateWindow"):
                        dlg.activateWindow()

            # Ensure the topmost modal dialog receives primary keyboard and active focus
            modal_dlgs = target_container.get_modal_dialogs() if hasattr(target_container, "get_modal_dialogs") else []
            if modal_dlgs:
                top_m = modal_dlgs[-1]
                top_m.raise_()
                if hasattr(top_m, "set_active"):
                    top_m.set_active(True)
                if hasattr(top_m, "activateWindow"):
                    top_m.activateWindow()
                if hasattr(top_m, "setFocus"):
                    top_m.setFocus()

        # If a specific child dialog was the target, focus it directly
        if container != target_container and hasattr(container, "raise_"):
            container.raise_()
            if hasattr(container, "activateWindow"):
                container.activateWindow()

        # Keep notifications always on top of windows
        if hasattr(self.desktop, "raise_notifications"):
            self.desktop.raise_notifications()

        # Keep dock preview popup on top of windows if visible
        # Keep fullscreen launcher on top if currently active
        if hasattr(self.desktop, "is_fullscreen_launcher_active") and self.desktop.is_fullscreen_launcher_active():
            launcher = getattr(self.desktop, "launcher", None)
            if launcher:
                launcher.raise_()

        popup = getattr(self.desktop, "_dock_preview_popup", None)
        if popup and popup.isVisible():
            popup.raise_()

    def get_dock_app_rect(self, app_id: str) -> Optional[QRect]:
        desktop = getattr(self, "desktop", None)
        if not desktop:
            return None
        clean_id = (app_id or "").replace("vitre-", "").split()[0]
        for host in (getattr(desktop, "dock", None), getattr(desktop, "bottom_panel", None)):
            if host and hasattr(host, "app_buttons") and host.app_buttons:
                btn = host.app_buttons.get(app_id) or host.app_buttons.get(clean_id)
                if btn and hasattr(btn, "isVisible") and btn.isVisible() and btn.width() > 0:
                    btn_pos = btn.mapTo(desktop, QPoint(0, 0))
                    return QRect(btn_pos.x(), btn_pos.y(), btn.width(), btn.height())
        return None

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

    def set_workspace(self, ws_idx: int):
        """Switches active workspace, toggles embedded-window visibility, and syncs the compositor.

        Two visibility models coexist during the embedded→top-level migration:
          * In-process `VitreWindowContainer` widgets are children of the
            Desktop surface — arvit cannot tag or hide them, so they keep
            using show/hide here.
          * Real top-level windows are tagged and hidden by the compositor,
            driven through the `arvit.sock` workspace channel.
        """
        from src.vitre_shell.services.workspace_service import workspace_service

        ws_idx = workspace_service.clamp(ws_idx)
        if self.active_workspace == ws_idx:
            # Even on a no-op local switch, forward it: the compositor may be
            # out of sync (e.g. it was changed from another client).
            workspace_service.set_active(ws_idx)
            return

        old_ws = self.active_workspace
        self._active_window_per_ws[old_ws] = self.active_window

        # Hide windows not in target workspace; show windows in target workspace
        for win in self.containers:
            win_ws = getattr(win, "workspace", 0)
            if win_ws == ws_idx:
                if win.window_state != WindowState.MINIMIZED:
                    win.show()
                    win.raise_()
                    if hasattr(win, "_raise_child_dialogs"):
                        win._raise_child_dialogs()
            else:
                win.hide()
                for dlg in getattr(win, "child_dialogs", []):
                    if dlg and hasattr(dlg, "hide"):
                        dlg.hide()

        if hasattr(self.desktop, "raise_notifications"):
            self.desktop.raise_notifications()

        self.active_workspace = ws_idx

        # Drive the compositor so top-level windows follow the same workspace.
        workspace_service.set_active(ws_idx)

        # Restore focus for the target workspace
        cand = self._active_window_per_ws.get(ws_idx)
        if cand and cand in self.containers and getattr(cand, "workspace", 0) == ws_idx and cand.window_state != WindowState.MINIMIZED:
            self.activate_window(cand)
        else:
            ws_wins = [w for w in self.containers if getattr(w, "workspace", 0) == ws_idx and w.window_state != WindowState.MINIMIZED]
            if ws_wins:
                self.activate_window(ws_wins[-1])
            else:
                self.clear_active_focus()

        self.workspace_changed.emit(ws_idx)
        self.save_workspaces_state()

        if hasattr(self.desktop, "_update_dock_indicators"):
            try:
                self.desktop._update_dock_indicators()
            except Exception:
                pass
        if hasattr(self.desktop, "_update_dock_active_app"):
            try:
                active_app = self.active_window.app_id if self.active_window else None
                self.desktop._update_dock_active_app(active_app)
            except Exception:
                pass

    def move_window_to_workspace(self, container: VitreWindowContainer, target_ws: int, animate: Optional[bool] = None):
        """Moves a window container to target_ws, performing an exit animation if on active workspace.

        Embedded widgets are retagged locally; if the container is backed by a
        real compositor surface (future top-level apps), the compositor is
        asked to move it too.
        """
        from src.vitre_shell.services.workspace_service import workspace_service

        target_ws = workspace_service.clamp(target_ws)
        current_ws = getattr(container, "workspace", 0)
        if current_ws == target_ws:
            return

        # Keep the compositor in sync when this window maps to a real surface.
        win_id = getattr(container, "instance_id", None) or getattr(container, "win_id", None)
        if win_id and str(win_id).startswith("0x"):
            workspace_service.move_window(str(win_id), target_ws)

        is_current_active_ws = (self.active_workspace == current_ws)
        was_active_window = (self.active_window == container)

        # 1. Slide and fade out exit animation if currently visible on active workspace
        if is_current_active_ws and container.isVisible() and container.window_state != WindowState.MINIMIZED:
            should_anim = container._should_animate(animate)
            pixmap = None
            try:
                if container.width() > 0 and container.height() > 0:
                    pixmap = container.grab()
            except Exception:
                pixmap = None

            if should_anim and pixmap and not pixmap.isNull():
                parent = container.parentWidget() or self.desktop
                start_rect = container.geometry()
                dx = 220 if target_ws > current_ws else -220
                end_rect = start_rect.translated(dx, 0)
                end_rect = end_rect.adjusted(16, 16, -16, -16)

                overlay = WindowAnimationOverlay(pixmap, parent=parent)
                container._current_overlay = overlay
                overlay.animate(
                    start_rect=start_rect,
                    end_rect=end_rect,
                    start_opacity=1.0,
                    end_opacity=0.0,
                    duration=240,
                    easing=QEasingCurve.Type.OutCubic,
                    on_finished=lambda: setattr(container, "_current_overlay", None)
                )

        # 2. Update container's workspace
        container.workspace = target_ws
        container.workspace_changed.emit(target_ws)

        # 3. Handle visibility & child dialogs
        if self.active_workspace == target_ws:
            if container.window_state != WindowState.MINIMIZED:
                container.show()
                container.raise_()
                if hasattr(container, "_raise_child_dialogs"):
                    container._raise_child_dialogs()
                self.activate_window(container)
        else:
            container.hide()
            for dlg in getattr(container, "child_dialogs", []):
                if dlg and hasattr(dlg, "hide"):
                    dlg.hide()

        # 4. Update focus on the current workspace if this window was active
        if was_active_window:
            ws_wins = [w for w in self.containers if getattr(w, "workspace", 0) == self.active_workspace and w != container and w.window_state != WindowState.MINIMIZED]
            if ws_wins:
                self.activate_window(ws_wins[-1])
            else:
                self.clear_active_focus()

        # 5. Track active window candidate for workspaces
        self._active_window_per_ws[target_ws] = container
        if self._active_window_per_ws.get(current_ws) == container:
            self._active_window_per_ws[current_ws] = self.active_window

        # 6. Emit window count change and refresh dock
        self.window_count_changed.emit(container.app_id, self.get_window_count_for_app(container.app_id))
        self.save_workspaces_state()

        if hasattr(self.desktop, "_update_dock_indicators"):
            try:
                self.desktop._update_dock_indicators()
            except Exception:
                pass
        if hasattr(self.desktop, "_update_dock_active_app"):
            try:
                active_app = self.active_window.app_id if self.active_window else None
                self.desktop._update_dock_active_app(active_app)
            except Exception:
                pass


    def save_workspaces_state(self):
        """Persists the layout, geometry, states, and open windows of all 4 workspaces."""
        try:
            from src.vitre_shell.core.config import USER_CONFIG_DIR, config
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            state_file = USER_CONFIG_DIR / "workspaces_state.json"

            ws_data = {str(i): {"windows": []} for i in range(4)}
            for win in self.containers:
                w_idx = getattr(win, "workspace", 0)
                if 0 <= w_idx < 4:
                    geo = win.geometry()
                    norm_geo = getattr(win, "_normal_geometry", geo)
                    state_str = win.window_state.value if hasattr(win.window_state, "value") else str(win.window_state)
                    win_info = {
                        "app_id": win.app_id,
                        "instance_id": getattr(win, "instance_id", win.app_id),
                        "title": win.title,
                        "icon_name": win.icon_name,
                        "geometry": [geo.x(), geo.y(), geo.width(), geo.height()],
                        "normal_geometry": [norm_geo.x(), norm_geo.y(), norm_geo.width(), norm_geo.height()],
                        "state": state_str,
                        "is_active": (win == self.active_window)
                    }
                    ws_data[str(w_idx)]["windows"].append(win_info)

            payload = {
                "active_workspace": self.active_workspace,
                "workspaces": ws_data
            }
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

            config.set("workspaces.active", self.active_workspace, auto_save=False)
            config.set("workspaces.saved_state", ws_data, auto_save=True)
        except Exception as e:
            print(f"[WindowManager] Failed to save workspace state: {e}")

    def load_workspaces_state(self) -> dict:
        """Loads the saved workspace state from disk or config."""
        try:
            from src.vitre_shell.core.config import USER_CONFIG_DIR, config
            state_file = USER_CONFIG_DIR / "workspaces_state.json"
            if state_file.exists():
                with open(state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            saved = config.get("workspaces.saved_state", {})
            if saved:
                return {
                    "active_workspace": int(config.get("workspaces.active", 0)),
                    "workspaces": saved
                }
        except Exception as e:
            print(f"[WindowManager] Failed to load workspace state: {e}")
        return {}

    def toggle_app(
        self,
        app_id: str,
        title: str,
        content_factory: Callable[[], QWidget],
        icon_name: str = "app",
        initial_size: QSize = QSize(960, 620),
        was_active: Optional[bool] = None
    ):
        """
        Toggles or cycles application window(s) when clicking dock icon:
        - If windows exist on current workspace: cycles/minimizes/restores.
        - If 0 windows on current workspace: opens a new instance on current workspace.
        """
        app_windows_current = self.get_windows_for_app(app_id, workspace=self.active_workspace)

        if not app_windows_current:
            self.open_app(app_id, title, content_factory, icon_name, initial_size)
            return

        if was_active is None:
            if hasattr(self.desktop, "_is_app_active"):
                was_active = self.desktop._is_app_active(app_id)
            else:
                was_active = (self.active_window in app_windows_current)

        if len(app_windows_current) == 1:
            container = app_windows_current[0]
            is_min = (container.window_state == WindowState.MINIMIZED) or container.isHidden()
            if is_min:
                self.activate_window(container)
                if hasattr(self.desktop, "_set_app_active"):
                    self.desktop._set_app_active(app_id, True)
            elif was_active is False:
                self.activate_window(container)
                if hasattr(self.desktop, "_set_app_active"):
                    self.desktop._set_app_active(app_id, True)
            elif was_active is True or (container == self.active_window):
                self.minimize_app(container)
                if hasattr(self.desktop, "_set_app_active"):
                    self.desktop._set_app_active(app_id, False)
            else:
                clean_id = (app_id or "").strip().lower()
                last_act = getattr(self.desktop, "_last_active_app_id", None) if hasattr(self, "desktop") else None
                matches_last = bool(last_act and (clean_id in last_act.lower() or last_act.lower() in clean_id))
                all_visible = [c for c in self.containers if c.window_state != WindowState.MINIMIZED and not c.isHidden()]
                is_only_visible = (len(all_visible) <= 1)

                if (container == self.active_window) or matches_last or is_only_visible:
                    self.minimize_app(container)
                    if hasattr(self.desktop, "_set_app_active"):
                        self.desktop._set_app_active(app_id, False)
                else:
                    self.activate_window(container)
                    if hasattr(self.desktop, "_set_app_active"):
                        self.desktop._set_app_active(app_id, True)
        else:
            if not hasattr(self, "_cycle_indices"):
                self._cycle_indices = {}

            if self.active_window in app_windows_current:
                curr_idx = app_windows_current.index(self.active_window)
                next_idx = (curr_idx + 1) % len(app_windows_current)
            elif was_active:
                curr_idx = self._cycle_indices.get(app_id, 0)
                next_idx = (curr_idx + 1) % len(app_windows_current)
            else:
                next_idx = 0

            self._cycle_indices[app_id] = next_idx
            next_win = app_windows_current[next_idx]
            self.activate_window(next_win)
            if hasattr(self.desktop, "_set_app_active"):
                self.desktop._set_app_active(app_id, True)

    def close_app(self, app_id_or_instance_id: str, workspace: Optional[int] = None):
        """Closes all matching windows for an app_id or a specific instance_id, optionally filtered by workspace."""
        targets = [
            c for c in list(self.containers)
            if (c.app_id == app_id_or_instance_id or getattr(c, "instance_id", "") == app_id_or_instance_id)
            and (workspace is None or getattr(c, "workspace", 0) == workspace)
        ]
        for c in targets:
            c.close_window()

    def _on_window_closed(self, container: VitreWindowContainer):
        app_id = container.app_id
        if container in self.containers:
            self.containers.remove(container)
        if container in self._mru_containers:
            self._mru_containers.remove(container)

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
            visible_windows = [w for w in self.containers if getattr(w, "workspace", 0) == self.active_workspace and w.window_state != WindowState.MINIMIZED]
            if visible_windows:
                self.activate_window(visible_windows[-1])
            else:
                self.active_window = None
                self.active_window_changed.emit(None)

        self.window_closed.emit(app_id)
        self.window_count_changed.emit(app_id, self.get_window_count_for_app(app_id))
        self.save_workspaces_state()

    def _on_window_activated(self, container: VitreWindowContainer):
        for win in self.containers:
            if win != container:
                win.set_active(False)
        self.active_window = container
        self._active_window_per_ws[self.active_workspace] = container
        if container in self._mru_containers:
            self._mru_containers.remove(container)
        self._mru_containers.insert(0, container)
        self.active_window_changed.emit(container.app_id)
        self.save_workspaces_state()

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

    def get_windows_for_app(self, app_id: str, workspace: Optional[int] = None) -> List[VitreWindowContainer]:
        """Returns all open window containers for the given app_id, optionally filtered by workspace."""
        if workspace is not None:
            return [c for c in self.containers if c.app_id == app_id and getattr(c, "workspace", 0) == workspace]
        return [c for c in self.containers if c.app_id == app_id]

    def get_all_windows_and_dialogs_for_app(self, app_id: str, workspace: Optional[int] = None) -> List[QWidget]:
        """Returns all open window containers and their visible child dialogs for the given app_id."""
        result = []
        containers = self.get_windows_for_app(app_id, workspace=workspace)
        for c in containers:
            result.append(c)
            for dlg in getattr(c, "child_dialogs", []):
                if dlg and (dlg.isVisible() or not dlg.isHidden()) and dlg not in result:
                    result.append(dlg)
        return result

    def get_window_count_for_app(self, app_id: str, workspace: Optional[int] = None) -> int:
        """Returns the number of open window instances for the given app_id."""
        return len(self.get_windows_for_app(app_id, workspace=workspace))

    def get_app_window_counts(self, current_workspace_only: bool = False) -> Dict[str, int]:
        """Returns a mapping of app_id to open window count."""
        counts: Dict[str, int] = {}
        for c in self.containers:
            if current_workspace_only and getattr(c, "workspace", 0) != self.active_workspace:
                continue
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

    def get_mru_windows(self, workspace: Optional[int] = None) -> List[VitreWindowContainer]:
        """Returns open window containers ordered by Most Recently Used (MRU), optionally filtered by workspace."""
        mru = [c for c in self._mru_containers if c in self.containers]
        for c in self.containers:
            if c not in mru:
                mru.append(c)
        if workspace is not None:
            return [c for c in mru if getattr(c, "workspace", 0) == workspace]
        return list(mru)


__all__ = ["VitreWindowManager", "SINGLE_INSTANCE_APPS"]

