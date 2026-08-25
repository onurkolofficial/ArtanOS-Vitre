"""
LinOS Desktop Environment - Native Qt6 Shell (entry point)

Replaces the web/kiosk UI (src/linos_shell/ui + main.py HTTP server) with a
pure PySide6 desktop shell. The Python backend services are imported and
driven directly through ServiceBridge — no HTTP server is required for the
shell itself (the web app server can still run independently for the web
apps bundled with LinOS).

Run on Debian (Wayland):
    QT_QPA_PLATFORM=wayland python3 src/linos_shell/main.py

Dev preview on any platform:
    python3 src/linos_shell/main.py
"""

import sys
import os
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QShortcut, QKeySequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.linos_shell.core.config import config  # noqa: E402
from src.linos_shell.theme import Theme  # noqa: E402
from src.linos_shell.bridge import ServiceBridge  # noqa: E402
from src.linos_shell.i18n import _, set_language, is_rtl  # noqa: E402
from src.linos_shell.widgets import (  # noqa: E402
    WallpaperLayer, Panel, Dock, Launcher, NotificationStack, OSD,
)


class Desktop(QWidget):
    def __init__(self, bridge: ServiceBridge, theme: Theme):
        super().__init__()
        self.bridge = bridge
        self.theme = theme
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setObjectName("desktop")

        # background wallpaper (manually positioned, lowest z)
        self.wallpaper = WallpaperLayer(theme)
        self.wallpaper.setParent(self)
        self.wallpaper.lower()

        # overlays
        self.launcher = Launcher(bridge, theme, self)
        self.notif_stack = NotificationStack(bridge, theme, self)
        self.osd = OSD(theme, self)

        # panel(s) + dock via layout
        panel_mode = theme.config.get("panel.mode", "bottom")
        dock_enabled = theme.config.get("dock.enabled", True)
        dock_pos = theme.config.get("dock.position", "bottom")

        self.panels = []
        self.top_panel = None
        if panel_mode == "dual":
            self.top_panel = Panel(bridge, theme, variant="top", parent=self)
            self.top_panel.open_launcher.connect(self.toggle_launcher)
            self.panels.append(self.top_panel)

        self.bottom_panel = Panel(
            bridge, theme,
            variant="dual_bottom" if panel_mode == "dual" else "single_bottom",
            parent=self,
        )
        self.bottom_panel.open_launcher.connect(self.toggle_launcher)
        self.panels.append(self.bottom_panel)

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(0)

        if self.top_panel is not None:
            self.root.addWidget(self.top_panel)

        center = QWidget()
        self.root.addWidget(center, 1)
        if dock_enabled and dock_pos in ("left", "right"):
            ch = QHBoxLayout(center)
            ch.setContentsMargins(0, 0, 0, 0)
            ch.setSpacing(0)
            self.dock = Dock(bridge, theme, self)
            ch.addWidget(self.dock)
            ch.addStretch(1)
        else:
            center.setLayout(QVBoxLayout())
            center.layout().setContentsMargins(0, 0, 0, 0)

        if dock_enabled and dock_pos == "bottom":
            self.dock = Dock(bridge, theme, self)
            self.root.addWidget(self.dock)
        self.root.addWidget(self.bottom_panel)

        # signals
        bridge.snapshot_ready.connect(self.on_snapshot)
        bridge.notification_popup.connect(self.notif_stack.add)
        bridge.osd_show.connect(self.osd.show_osd)

        # global shortcut: Super / Meta opens launcher
        QShortcut(QKeySequence("Meta"), self, self.toggle_launcher)
        QShortcut(QKeySequence("Meta+Space"), self, self.toggle_launcher)

        self.resize(
            QGuiApplication.primaryScreen().size()
            if QGuiApplication.primaryScreen() else QApplication.primaryScreen().size()
        )

    def toggle_launcher(self):
        if self.launcher.isVisible():
            self.launcher.hide()
        else:
            self.launcher.resize(self.size())
            self.launcher.raise_()
            self.launcher.show()

    def on_snapshot(self, state: dict):
        for p in self.panels:
            p.update_state(state)
        wp = state.get("wallpaper", {}).get("current", "")
        if wp:
            self.wallpaper.set_wallpaper(wp)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.wallpaper.setGeometry(self.rect())
        self.launcher.setGeometry(self.rect())
        # notification stack: top-right
        w, h = 320, 320
        self.notif_stack.setGeometry(
            self.width() - w - 12, 12, w, self.height() - 24
        )
        # osd: center-bottom
        self.osd.move(
            (self.width() - self.osd.width()) // 2,
            self.height() - self.osd.height() - 90,
        )


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LinOS")
    app.setDesktopFileName("linos")

    # Internationalization: pick language from config ("locale") or the system.
    set_language(config.get("locale", "auto"))
    if is_rtl():
        QApplication.setLayoutDirection(Qt.RightToLeft)
    else:
        QApplication.setLayoutDirection(Qt.LeftToRight)

    theme = Theme(config)
    theme.apply(app)

    bridge = ServiceBridge(poll_ms=1000)

    desktop = Desktop(bridge, theme)
    desktop.showFullScreen()

    # initial refresh
    bridge.poll()

    # emit a welcome notification through the shared service
    from src.linos_shell.services.notifications import notification_service
    notification_service.notify(
        "LinOS Shell", _("Desktop ready (native)"),
        _("Running on PySide6."), icon="preferences-system"
    )

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
