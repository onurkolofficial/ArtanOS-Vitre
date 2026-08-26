"""
QLinOSPanel — Panel için özel sınıf.
Mevcut widgets.py:620 Panel davranışını miras alır, tam yükseklik buton normalizasyonu dahildir.
"""

from PySide6.QtWidgets import QHBoxLayout, QWidget, QPushButton, QSizePolicy
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QCursor
from .base import QLinOSWindow


class QLinOSPanel(QLinOSWindow):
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

        layout.addStretch(1)

        if self.variant == "top":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = QWidget(self)
            self.dock_layout = QHBoxLayout(self.dock_container)
            self.dock_layout.setContentsMargins(0, 0, 0, 0)
            self.dock_layout.setSpacing(6)
            self._build_dock_apps(theme, bridge)
            layout.addWidget(self.dock_container)

        layout.addStretch(1)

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

    def _build_dock_apps(self, theme, bridge):
        from ..services.apps_manager import apps_manager
        from ..widgets import DockAppButton
        pinned = theme.config.get("dock.pinnedApps", []) if theme and hasattr(theme, "config") else []
        app_map = {a["id"]: a for a in apps_manager.apps}
        for a in apps_manager.apps:
            app_map[f"{a['id']}.desktop"] = a
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if cleaned in aid or cleaned in aname or (cleaned == "nautilus" and "files" in aid) or (cleaned == "systemmonitor" and "sysmon" in aid) or (cleaned == "firefox" and "browser" in aid):
                        if a not in matched:
                            matched.append(a)
                            break
        if not matched:
            matched = apps_manager.apps
        self.app_buttons = {}
        dock_h = theme.dock_height - 6 if theme else 46
        for app in matched:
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
            self.brand_btn.setIcon(SvgIconHelper.icon("linos", self.theme.text, 16))
        if hasattr(self, "tray_btn") and self.tray_btn:
            icon_name = "chevron_down" if getattr(self.tray_btn, "is_open", False) else "chevron_up"
            self.tray_btn.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))
        if hasattr(self, "status_pill") and self.status_pill:
            self.status_pill.update_theme()
        if hasattr(self, "notif_btn") and self.notif_btn:
            self.notif_btn.update()
        if hasattr(self, "workspaces") and self.workspaces:
            self.workspaces._refresh()
        if hasattr(self, "power_btn") and self.power_btn:
            self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.accent, 16))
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
