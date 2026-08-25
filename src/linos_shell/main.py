"""
LinOS Desktop Environment - Native Qt6 Shell (entry point)

Features hardware-accelerated frosted glass backdrop blur, floating rounded top & bottom bars,
System Tray flyout, Quick Settings Control Center flyout, Monthly Calendar flyout,
Notification Center flyout, Desktop Shortcuts layer, and Desktop Context Menu.
Synchronized with screenshots and .BackupWeb/src/linos_shell/ui/index.html & css/style.css.
"""

import sys
import os
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget, QMenu
from PySide6.QtCore import Qt, QSize, QPoint
from PySide6.QtGui import QGuiApplication, QShortcut, QKeySequence, QPixmap, QImage, QAction

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.linos_shell.core.config import config  # noqa: E402
from src.linos_shell.theme import Theme  # noqa: E402
from src.linos_shell.bridge import ServiceBridge  # noqa: E402
from src.linos_shell.i18n import _, set_language, is_rtl  # noqa: E402
from src.linos_shell.widgets import (  # noqa: E402
    WallpaperLayer, DesktopShortcutsLayer, Panel, Dock, Launcher,
    NotificationStack, OSD, SystemTrayFlyout, QuickSettingsFlyout, CalendarFlyout,
    NotificationCenterFlyout,
)


class Desktop(QWidget):
    def __init__(self, bridge: ServiceBridge, theme: Theme):
        super().__init__()
        self.bridge = bridge
        self.theme = theme
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setObjectName("desktop")

        self.blurred_wallpaper = None

        # 1. Background wallpaper (lowest z)
        self.wallpaper = WallpaperLayer(theme, self)
        self.wallpaper.lower()
        from src.linos_shell.services.wallpaper_service import wallpaper_service
        if wallpaper_service.current_wallpaper:
            self.wallpaper.set_wallpaper(wallpaper_service.current_wallpaper)

        # 2. Desktop shortcuts grid layer
        self.shortcuts = DesktopShortcutsLayer(bridge, theme, self)

        # 3. Overlays & Flyouts
        self.launcher = Launcher(bridge, theme, self)
        self.notif_stack = NotificationStack(bridge, theme, self)
        self.osd = OSD(theme, self)
        self.tray_flyout = SystemTrayFlyout(bridge, theme, self)
        self.quick_settings = QuickSettingsFlyout(bridge, theme, self)
        self.calendar = CalendarFlyout(theme, self)
        self.notif_center = NotificationCenterFlyout(bridge, theme, self)

        # 4. Floating panel(s) & Dock
        self._build_panels()

        # 5. Signal connections
        bridge.snapshot_ready.connect(self.on_snapshot)
        bridge.notification_popup.connect(self.notif_stack.add)
        bridge.notification_popup.connect(self.notif_center.add_notification)
        bridge.osd_show.connect(self.osd.show_osd)

        # 6. Global shortcuts
        QShortcut(QKeySequence("Meta"), self, self.toggle_launcher)
        QShortcut(QKeySequence("Meta+Space"), self, self.toggle_launcher)
        QShortcut(QKeySequence("Ctrl+Alt+T"), self, lambda: bridge.launch_app("linos-terminal"))

        self.resize(
            QGuiApplication.primaryScreen().size()
            if QGuiApplication.primaryScreen() else QApplication.primaryScreen().size()
        )

    def _build_panels(self):
        panel_mode = self.theme.config.get("panel.mode", "bottom")
        dock_enabled = self.theme.config.get("dock.enabled", True)

        self.panels = []
        self.top_panel = None
        self.bottom_panel = None
        self.dock = None

        if panel_mode == "dual":
            # Dual mode: Floating Top bar + Centered floating dock at bottom
            self.top_panel = Panel(self.bridge, self.theme, variant="top", parent=self)
            self.top_panel.open_launcher.connect(self.toggle_launcher)
            self.top_panel.toggle_tray.connect(self.toggle_tray)
            self.top_panel.toggle_quick_settings.connect(self.toggle_quick_settings)
            self.top_panel.toggle_calendar.connect(self.toggle_calendar)
            self.top_panel.toggle_notifications.connect(self.toggle_notifications)
            self.panels.append(self.top_panel)
            if dock_enabled:
                self.dock = Dock(self.bridge, self.theme, parent=self)
        else:
            # Single bottom mode: Floating/centered bottom bar
            self.bottom_panel = Panel(self.bridge, self.theme, variant="single_bottom", parent=self)
            self.bottom_panel.open_launcher.connect(self.toggle_launcher)
            self.bottom_panel.toggle_tray.connect(self.toggle_tray)
            self.bottom_panel.toggle_quick_settings.connect(self.toggle_quick_settings)
            self.bottom_panel.toggle_calendar.connect(self.toggle_calendar)
            self.bottom_panel.toggle_notifications.connect(self.toggle_notifications)
            self.panels.append(self.bottom_panel)

    def _update_blurred_backdrop(self):
        """Generates a high-performance frosted glass blurred version of the current wallpaper."""
        wp_path = getattr(self.wallpaper, "_path", "")
        if not wp_path or not Path(wp_path).exists():
            return
        pm = QPixmap(wp_path)
        if pm.isNull():
            return
        w = max(self.width(), 320)
        h = max(self.height(), 240)
        scaled = pm.scaled(QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        crop_x = max(0, (scaled.width() - w) // 2)
        crop_y = max(0, (scaled.height() - h) // 2)
        scaled_cropped = scaled.copy(crop_x, crop_y, w, h)
        img = scaled_cropped.toImage()

        # Multi-pass downscale/upscale Gaussian box blur
        s1 = img.scaled(QSize(max(1, w // 20), max(1, h // 20)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        s2 = s1.scaled(QSize(max(1, w // 8), max(1, h // 8)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        blurred = s2.scaled(QSize(w, h), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.blurred_wallpaper = QPixmap.fromImage(blurred)

        if self.top_panel:
            self.top_panel.update()
        if self.bottom_panel:
            self.bottom_panel.update()
        if self.dock:
            self.dock.update()
        if self.tray_flyout.isVisible():
            self.tray_flyout.update()
        if self.quick_settings.isVisible():
            self.quick_settings.update()
        if self.calendar.isVisible():
            self.calendar.update()
        if self.notif_center.isVisible():
            self.notif_center.update()

    def toggle_launcher(self):
        self._hide_flyouts()
        if self.launcher.isVisible():
            self.launcher.hide()
        else:
            self.launcher.resize(self.size())
            self.launcher.raise_()
            self.launcher.show()

    def toggle_tray(self):
        if self.tray_flyout.isVisible():
            self.tray_flyout.hide()
            self._set_tray_icon_open(False)
        else:
            self._hide_flyouts()
            target = self.top_panel if self.top_panel else self.bottom_panel
            if target and hasattr(target, "tray_btn"):
                pos = target.tray_btn.mapTo(self, QPoint(0, 0))
                x = min(self.width() - self.tray_flyout.width() - 8, max(8, pos.x() - 100))
                y = target.geometry().bottom() + 8 if self.top_panel else target.geometry().top() - self.tray_flyout.height() - 8
            else:
                x = self.width() - self.tray_flyout.width() - 12
                y = 60
            self.tray_flyout.move(x, y)
            self.tray_flyout.raise_()
            self.tray_flyout.show()
            self.tray_flyout.update()
            self._set_tray_icon_open(True)

    def toggle_quick_settings(self):
        if self.quick_settings.isVisible():
            self.quick_settings.hide()
        else:
            self._hide_flyouts()
            if self.top_panel:
                pos = self.top_panel.status_pill.mapTo(self, QPoint(0, 0))
                x = min(self.width() - self.quick_settings.width() - 8, max(8, pos.x() - 120))
                y = self.top_panel.geometry().bottom() + 8
            elif self.bottom_panel:
                pos = self.bottom_panel.status_pill.mapTo(self, QPoint(0, 0))
                x = min(self.width() - self.quick_settings.width() - 8, max(8, pos.x() - 120))
                y = self.bottom_panel.geometry().top() - self.quick_settings.height() - 8
            else:
                x = self.width() - self.quick_settings.width() - 12
                y = 60
            self.quick_settings.move(x, y)
            self.quick_settings.raise_()
            self.quick_settings.show()
            self.quick_settings.update()

    def toggle_calendar(self):
        if self.calendar.isVisible():
            self.calendar.hide()
        else:
            self._hide_flyouts()
            target = self.top_panel if self.top_panel else self.bottom_panel
            if target and hasattr(target, "clock"):
                pos = target.clock.mapTo(self, QPoint(0, 0))
                x = max(8, min(self.width() - self.calendar.width() - 8, pos.x() + (target.clock.width() - self.calendar.width()) // 2))
                y = target.geometry().bottom() + 8 if self.top_panel else target.geometry().top() - self.calendar.height() - 8
            else:
                x = (self.width() - self.calendar.width()) // 2
                y = 60
            self.calendar.move(x, y)
            self.calendar.raise_()
            self.calendar.show()
            self.calendar.update()

    def toggle_notifications(self):
        if self.notif_center.isVisible():
            self.notif_center.hide()
        else:
            self._hide_flyouts()
            target = self.top_panel if self.top_panel else self.bottom_panel
            if target and hasattr(target, "notif_btn"):
                pos = target.notif_btn.mapTo(self, QPoint(0, 0))
                x = min(self.width() - self.notif_center.width() - 8, max(8, pos.x() - 320))
                y = target.geometry().bottom() + 8 if self.top_panel else target.geometry().top() - self.notif_center.height() - 8
            else:
                x = self.width() - self.notif_center.width() - 12
                y = 60
            self.notif_center.move(x, y)
            self.notif_center.raise_()
            self.notif_center.show()
            self.notif_center.update()

    def _set_tray_icon_open(self, is_open: bool):
        for p in self.panels:
            if hasattr(p, "tray_btn"):
                p.tray_btn.set_open(is_open)

    def _hide_flyouts(self):
        self.tray_flyout.hide()
        self.quick_settings.hide()
        self.calendar.hide()
        self.notif_center.hide()
        self._set_tray_icon_open(False)

    def toggle_theme(self):
        new_mode = "light" if self.theme.mode == "dark" else "dark"
        self.theme.mode = new_mode
        self.theme.config.set("theme.mode", new_mode)
        self.theme.__init__(self.theme.config)
        self.theme.apply(QApplication.instance())
        self._update_blurred_backdrop()
        self.update()

    def toggle_panel_mode(self):
        cur_mode = self.theme.config.get("panel.mode", "bottom")
        new_mode = "dual" if cur_mode == "bottom" else "bottom"
        self.theme.config.set("panel.mode", new_mode)
        if self.top_panel:
            self.top_panel.deleteLater()
        if self.bottom_panel:
            self.bottom_panel.deleteLater()
        if self.dock:
            self.dock.deleteLater()
        self._build_panels()
        self._layout_floating_widgets()
        self._update_blurred_backdrop()

    def show_desktop_context_menu(self, global_pos: QPoint):
        self._hide_flyouts()
        menu = QMenu(self)

        act_new_folder = menu.addAction(_("📁 New Folder"))
        act_new_folder.triggered.connect(self._create_desktop_folder)

        act_new_doc = menu.addAction(_("📄 New Text Document"))
        act_new_doc.triggered.connect(self._create_desktop_doc)

        menu.addSeparator()

        act_store = menu.addAction(_("🛍️ LinOS Store"))
        act_store.triggered.connect(lambda: self.bridge.launch_app("linos-store"))

        act_settings = menu.addAction(_("⚙️ Desktop Settings"))
        act_settings.triggered.connect(lambda: self.bridge.launch_app("linos-settings"))

        act_next_wp = menu.addAction(_("🖼️ Next Wallpaper"))
        act_next_wp.triggered.connect(self.bridge.next_wallpaper)

        act_term = menu.addAction(_("💻 Open Terminal"))
        act_term.triggered.connect(lambda: self.bridge.launch_app("linos-terminal"))

        act_files = menu.addAction(_("📁 File Manager"))
        act_files.triggered.connect(lambda: self.bridge.launch_app("linos-files"))

        menu.addSeparator()

        theme_label = _("🎨 Switch to Light Theme") if self.theme.mode == "dark" else _("🎨 Switch to Dark Theme")
        act_theme = menu.addAction(theme_label)
        act_theme.triggered.connect(self.toggle_theme)

        panel_label = _("🎛️ Switch to Single Bottom Bar") if self.theme.config.get("panel.mode", "bottom") == "dual" else _("🎛️ Switch to Dual Bars")
        act_panel = menu.addAction(panel_label)
        act_panel.triggered.connect(self.toggle_panel_mode)

        menu.exec(global_pos)

    def show_session_menu(self, global_pos: QPoint):
        self._hide_flyouts()
        menu = QMenu(self)
        for label, action in (
            (_("💤 Suspend"), "suspend"),
            (_("🔄 Restart"), "reboot"),
            (_("🛑 Shut Down"), "poweroff"),
            (_("🔒 Lock"), "lock"),
            (_("🚪 Log Out"), "logout"),
        ):
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, a=action: self.bridge.power_action(a))
        menu.exec(global_pos)

    def _create_desktop_folder(self):
        desktop_dir = Path.home() / "Desktop"
        desktop_dir.mkdir(parents=True, exist_ok=True)
        i = 1
        while (desktop_dir / f"Yeni Klasör {i}" if i > 1 else desktop_dir / "Yeni Klasör").exists():
            i += 1
        target = desktop_dir / f"Yeni Klasör {i}" if i > 1 else desktop_dir / "Yeni Klasör"
        target.mkdir(exist_ok=True)
        self.bridge.show_notification({
            "app_name": "LinOS",
            "summary": _("Folder Created"),
            "body": target.name,
            "timeout_ms": 3000,
        })

    def _create_desktop_doc(self):
        desktop_dir = Path.home() / "Desktop"
        desktop_dir.mkdir(parents=True, exist_ok=True)
        i = 1
        while (desktop_dir / f"Yeni Belge {i}.txt" if i > 1 else desktop_dir / "Yeni Belge.txt").exists():
            i += 1
        target = desktop_dir / f"Yeni Belge {i}.txt" if i > 1 else desktop_dir / "Yeni Belge.txt"
        target.write_text("", encoding="utf-8")
        self.bridge.show_notification({
            "app_name": "LinOS",
            "summary": _("Document Created"),
            "body": target.name,
            "timeout_ms": 3000,
        })

    def on_snapshot(self, state: dict):
        for p in self.panels:
            p.update_state(state)
        self.quick_settings.update_state(state)
        wp = state.get("wallpaper", {}).get("current", "")
        if wp and wp != getattr(self.wallpaper, "_path", ""):
            self.wallpaper.set_wallpaper(wp)
            self._update_blurred_backdrop()

    def showEvent(self, event):
        super().showEvent(event)
        self.wallpaper.setGeometry(0, 0, self.width(), self.height())
        self.wallpaper.lower()
        self.wallpaper._rescale()
        self.shortcuts.setGeometry(0, 0, self.width(), self.height())
        self._update_blurred_backdrop()
        self._layout_floating_widgets()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.wallpaper.setGeometry(0, 0, self.width(), self.height())
        self.wallpaper.lower()
        self.shortcuts.setGeometry(0, 0, self.width(), self.height())
        self.launcher.setGeometry(self.rect())
        self._update_blurred_backdrop()
        self._layout_floating_widgets()

    def mousePressEvent(self, event):
        self._hide_flyouts()
        super().mousePressEvent(event)

    def _layout_floating_widgets(self):
        # 1. Floating Top Navigation Panel (top: 6px, left: 8px, right: 8px)
        if self.top_panel:
            top_m = 6
            side_m = 8
            panel_w = self.width() - (2 * side_m)
            panel_h = self.theme.panel_height
            self.top_panel.setGeometry(side_m, top_m, panel_w, panel_h)
            self.top_panel.raise_()

        # 2. Notification stack: top-right, strictly below the top panel
        top_offset = (self.top_panel.geometry().bottom() + 10) if self.top_panel else 12
        w, h = 320, 320
        self.notif_stack.setGeometry(
            self.width() - w - 12, top_offset, w, self.height() - top_offset - 12
        )
        self.notif_stack.raise_()

        # 3. Centered Floating Dock (bottom: 10px)
        if self.dock:
            dock_w = self.dock.sizeHint().width()
            dock_h = self.theme.dock_height
            dock_x = (self.width() - dock_w) // 2
            dock_y = self.height() - dock_h - 10
            self.dock.setGeometry(dock_x, dock_y, dock_w, dock_h)
            self.dock.raise_()

        # 4. Single Bottom Panel (if bottom mode active)
        if self.bottom_panel:
            bot_m = 6
            side_m = 8
            panel_w = self.width() - (2 * side_m)
            panel_h = self.theme.dock_height
            self.bottom_panel.setGeometry(side_m, self.height() - panel_h - bot_m, panel_w, panel_h)
            self.bottom_panel.raise_()

        # 5. OSD: center-bottom, above the dock / bottom panel
        dock_h = self.theme.dock_height if (self.dock or self.bottom_panel) else 0
        self.osd.move(
            (self.width() - self.osd.width()) // 2,
            self.height() - self.osd.height() - dock_h - 24,
        )


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("LinOS")
    app.setDesktopFileName("linos")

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

    bridge.poll()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
