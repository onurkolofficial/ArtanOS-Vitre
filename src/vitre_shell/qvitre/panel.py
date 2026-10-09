"""
QVitrePanel — Panel için özel sınıf.
Mevcut widgets.py:620 Panel davranışını miras alır, tam yükseklik buton normalizasyonu dahildir.
"""

from PySide6.QtWidgets import QHBoxLayout, QWidget, QPushButton, QSizePolicy
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QCursor
from .base import QVitreWindow


class DockContainer(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAcceptDrops(True)
        self.app_buttons = {}
        self.dock_layout = QHBoxLayout(self)
        self.dock_layout.setContentsMargins(0, 0, 0, 0)
        self.dock_layout.setSpacing(6)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                import json
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                self.reorder_app_button(app_id, pos.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                import json
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                self.reorder_app_button(app_id, pos.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            return
        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        target_idx = 0
        for i in range(count):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if w and w is not dragged_btn:
                btn_center = w.x() + w.width() // 2
                if drop_x > btn_center:
                    target_idx = i + 1
                else:
                    target_idx = i
                    break

        target_idx = max(0, min(count - 1, target_idx))
        current_idx = lay.indexOf(dragged_btn)
        if current_idx != -1 and current_idx != target_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)

    def _save_dock_order(self):
        lay = self.dock_layout
        new_pinned = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if hasattr(w, "app"):
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)


class QVitrePanel(QVitreWindow):
    """Üst/alt panel. variant='top' | 'single_bottom'."""

    open_launcher = Signal()
    toggle_tray = Signal()
    toggle_quick_settings = Signal()
    toggle_calendar = Signal()
    toggle_notifications = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(theme=theme, radius=theme.radius_lg if theme else 8, parent=parent)
        self.bridge = bridge
        self.variant = variant
        self._vol = None

        if variant == "top":
            self.setObjectName("topPanel")
            self.height_hint = theme.panel_height if theme else 44
        else:
            self.setObjectName("singleBottomPanel")
            self.height_hint = theme.dock_height if theme else 52
        self.setFixedHeight(self.height_hint)

        self._build_ui(theme, bridge)

    def _build_ui(self, theme, bridge):
        # Lazy import to avoid circular
        from ..widgets import BrandButton, WorkspaceBar, ClockWidget, TrayToggleButton, StatusPill, NotifBadgeButton
        try:
            from ..components.panel import GpuPill, MailPill
            HAS_GPU_PILL = True
            HAS_MAIL_PILL = True
        except Exception:
            HAS_GPU_PILL = False
            HAS_MAIL_PILL = False
            GpuPill = None
            MailPill = None
        from PySide6.QtWidgets import QHBoxLayout

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        self.brand_btn = BrandButton(theme, self)
        self.brand_btn.clicked.connect(self.open_launcher)
        layout.addWidget(self.brand_btn)

        if self.variant == "top":
            self.workspaces = WorkspaceBar(theme, self)
            layout.addWidget(self.workspaces)
            try:
                from ..core.config import config
                hide_ws = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
                self.workspaces.setVisible(not hide_ws)
            except Exception:
                pass

        layout.addStretch(1)

        if self.variant == "top":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = DockContainer(theme, self)
            self.dock_layout = self.dock_container.dock_layout
            self._build_dock_apps(theme, bridge)
            layout.addWidget(self.dock_container)

        layout.addStretch(1)

        # GPU pill (vendor logo + live % °C)
        try:
            if HAS_GPU_PILL and GpuPill is not None:
                self.gpu_pill = GpuPill(theme, self)
                try:
                    # Use helpers that hide flyouts + blur before launch
                    from PySide6.QtCore import QTimer as _QT
                    def _launch_gpu():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-drivers --gpu-settings") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-drivers --gpu-settings")
                    def _launch_drv():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-drivers") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-drivers")
                    self.gpu_pill.clicked.connect(_launch_gpu)
                    self.gpu_pill.rightClicked.connect(_launch_drv)
                except Exception:
                    pass
                layout.addWidget(self.gpu_pill)
        except Exception:
            pass

        # Mail pill (mail icon + unread count badge)
        try:
            if HAS_MAIL_PILL and MailPill is not None:
                self.mail_pill = MailPill(theme, self)
                try:
                    from PySide6.QtCore import QTimer as _QT
                    def _launch_mail():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-mail") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-mail")
                    self.mail_pill.clicked.connect(_launch_mail)
                    self.mail_pill.rightClicked.connect(_launch_mail)
                except Exception:
                    pass
                layout.addWidget(self.mail_pill)
        except Exception:
            pass

        self.tray_btn = TrayToggleButton(theme, self)
        self.tray_btn.clicked.connect(self.toggle_tray)
        layout.addWidget(self.tray_btn)

        self.status_pill = StatusPill(theme, bridge, self)
        self.status_pill.clicked.connect(self.toggle_quick_settings)
        layout.addWidget(self.status_pill)

        self.notif_btn = NotifBadgeButton(theme, self)
        self.notif_btn.clicked.connect(self.toggle_notifications)
        layout.addWidget(self.notif_btn)

        if self.variant == "single_bottom":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)

        # Normalization — top panel buttons slightly shorter for a compact, clean look
        if self.variant == "top":
            inner_h = max(26, self.height_hint - 20)  # e.g. 50 -> 30, 44 -> 26
            icon_h = inner_h
        else:
            inner_h = max(32, self.height_hint - 10)  # e.g. 52 -> 42
            icon_h = inner_h
        for w in (self.brand_btn, self.clock, self.status_pill, getattr(self, "workspaces", None)):
            if w is not None:
                w.setFixedHeight(inner_h)
        for w in (self.tray_btn, self.notif_btn):
            w.setFixedSize(icon_h, icon_h)
        if hasattr(self, "gpu_pill") and self.gpu_pill:
            try:
                self.gpu_pill.setFixedHeight(inner_h)
            except Exception:
                pass
        if hasattr(self, "mail_pill") and self.mail_pill:
            try:
                self.mail_pill.setFixedHeight(inner_h)
            except Exception:
                pass

        self.update_alignment()

    def update_alignment(self):
        if self.variant != "single_bottom" or not hasattr(self, "dock_container"):
            return
        dock_width = self.theme.config.get("panel.dockWidth", "full") if self.theme and hasattr(self.theme, "config") else "full"
        app_align = self.theme.config.get("panel.appAlign", "center") if self.theme and hasattr(self.theme, "config") else "center"
        lay = self.layout()
        if not lay:
            return
        dock_idx = lay.indexOf(self.dock_container)
        if dock_idx > 0:
            left_idx = dock_idx - 1
            right_idx = dock_idx + 1
            if dock_width == "full":
                left_s = 1 if app_align in ("center", "right") else 0
                right_s = 1 if app_align in ("center", "left") else 0
            else:
                left_s = 1
                right_s = 1
            lay.setStretch(left_idx, left_s)
            lay.setStretch(right_idx, right_s)

    def _build_dock_apps(self, theme, bridge):
        from ..services.apps_manager import apps_manager
        from ..widgets import DockAppButton
        pinned = theme.config.get("dock.pinnedApps", []) if theme and hasattr(theme, "config") else []
        app_map = {a["id"]: a for a in apps_manager.apps}
        for a in apps_manager.apps:
            app_map[f"{a['id']}.desktop"] = a
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if cleaned in aid or cleaned in aname or (cleaned == "nautilus" and "files" in aid) or (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or (cleaned == "firefox" and "browser" in aid):
                        if a not in matched:
                            matched.append(a)
                            break
        if not matched:
            matched = apps_manager.apps
        self.app_buttons = self.dock_container.app_buttons
        dock_h = theme.dock_height - 6 if theme else 46
        for app in matched:
            # Vendor-specific icon for vitre-drivers
            try:
                if "driver" in str(app.get("id", "")).lower():
                    from ..services.gpu_tray_service import get_drivers_icon_name
                    v_icon = get_drivers_icon_name()
                    if v_icon != "driver":
                        app = dict(app)
                        app["icon"] = v_icon
            except Exception:
                pass
            btn = DockAppButton(app, theme, self)
            btn.setFixedSize(dock_h, dock_h)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): bridge.launch_app(e))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            from PySide6.QtCore import QPoint
            btn = getattr(self, "power_btn", None)
            if btn is not None:
                desktop.show_session_menu(btn.mapToGlobal(btn.rect().bottomRight()))
            else:
                # Fallback: show at panel center
                desktop.show_session_menu(self.mapToGlobal(self.rect().center()))

    def update_theme(self):
        from .svgicons import SvgIconHelper
        if hasattr(self, "brand_btn") and self.brand_btn:
            self.brand_btn.setIcon(SvgIconHelper.icon("artan", self.theme.text, 16))
        if hasattr(self, "tray_btn") and self.tray_btn:
            icon_name = "chevron_down" if getattr(self.tray_btn, "is_open", False) else "chevron_up"
            self.tray_btn.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))
        if hasattr(self, "gpu_pill") and self.gpu_pill:
            try:
                self.gpu_pill.theme = self.theme
                self.gpu_pill.update_theme()
            except Exception:
                pass
        if hasattr(self, "status_pill") and self.status_pill:
            self.status_pill.update_theme()
        if hasattr(self, "notif_btn") and self.notif_btn:
            self.notif_btn.update()
        if hasattr(self, "workspaces") and self.workspaces:
            self.workspaces._refresh()
        if hasattr(self, "power_btn") and self.power_btn:
            self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.accent, 16))
        self.update_alignment()
        self.update()

    def update_state(self, state: dict):
        if hasattr(self, "status_pill"):
            self.status_pill.update_state(state)
        if hasattr(self, "notif_btn"):
            self.notif_btn.set_unread(state.get("notifications", {}).get("count", 2))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 65
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self._vol = new
        self.bridge.set_volume(new)
