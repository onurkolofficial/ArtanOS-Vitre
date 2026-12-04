"""
Vitre Desktop Environment - Native Qt6 Shell (entry point)

Features hardware-accelerated frosted glass backdrop blur, floating rounded top & bottom bars,
System Tray flyout, Quick Settings Control Center flyout, Monthly Calendar flyout,
Notification Center flyout, Desktop Shortcuts layer, and Desktop Context Menu.
Synchronized with screenshots and .BackupWeb/src/vitre_shell/ui/index.html & css/style.css.
"""

import sys
import os
import json
import logging
from pathlib import Path
from typing import Any, Optional, List, Dict, Union, Tuple

# Suppress Qt font database OpenType script warnings (e.g. script 11 Arabic/Persian font warnings)
if "QT_LOGGING_RULES" not in os.environ:
    os.environ["QT_LOGGING_RULES"] = "qt.text.font.db=false"
elif "qt.text.font.db=false" not in os.environ["QT_LOGGING_RULES"]:
    os.environ["QT_LOGGING_RULES"] += ";qt.text.font.db=false"

logger = logging.getLogger("ArtanOS.Shell")

from PySide6.QtWidgets import (
    QApplication, QWidget, QGraphicsScene, QGraphicsPixmapItem, QGraphicsBlurEffect,
    QRubberBand,
)
from PySide6.QtCore import Qt, QSize, QPoint, QRectF, QRect, QEvent, QObject, QLoggingCategory, QTimer
from PySide6.QtGui import QGuiApplication, QShortcut, QKeySequence, QPixmap, QImage, QAction, QPainter

QLoggingCategory.setFilterRules("qt.text.font.db=false\nqt.text.font.db.warning=false")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config  # noqa: E402
from src.vitre_shell.core.theme import Theme  # noqa: E402
from src.vitre_shell.core.bridge import ServiceBridge  # noqa: E402
from src.vitre_shell.core.i18n import _, set_language, is_rtl  # noqa: E402
from src.vitre_shell.widgets import (  # noqa: E402
    WallpaperLayer, DesktopShortcutsLayer, Dock, Launcher, FullscreenBlurOverlay,
    NotificationStack, OSD, SystemTrayFlyout, QuickSettingsFlyout, CalendarFlyout,
    NotificationCenterFlyout, _extract_drag_paths, is_widget_valid,
    ShellTopPanel, ShellBottomPanel,
)
from src.vitre_shell.core.blur import SharedBlurProvider  # noqa: E402
from src.vitre_shell.window_manager import VitreWindowManager, VitreWindowContainer, WindowState  # noqa: E402
from src.vitre_ui import VitrePanel, VitreMenu, VitreOSD, VitreLockScreen, LockScreenOverlay  # noqa: E402
from src.vitre_shell.services.session import session_service  # noqa: E402
from src.vitre_shell.services.cursor_service import cursor_service, install_global_cursor_filter  # noqa: E402
from src.vitre_shell.core.event_bus import bus  # noqa: E402
from src.vitre_ui import VitreWindowSwitcher, AltTabSwitcherOverlay  # noqa: E402
from src.vitre_shell.services.external_windows import (  # noqa: E402
    OVERLAY_OFF, OVERLAY_MENU, OVERLAY_PEEK,
)


class AltTabEventFilter(QObject):
    """
    Global event filter for Alt+Tab window switching.
    Captures Alt+Tab and navigation keys across all in-process windows and dialogs,
    and commits window activation as soon as the Alt key is released.
    """
    def __init__(self, desktop: "Desktop"):
        super().__init__(desktop)
        self.desktop = desktop

    def eventFilter(self, watched, event):
        etype = event.type()
        ws = getattr(self.desktop, "window_switcher", None)

        if etype == QEvent.Type.ShortcutOverride:
            key = event.key()
            mods = event.modifiers()
            is_alt = bool(mods & Qt.KeyboardModifier.AltModifier)
            is_ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            is_meta = bool(mods & Qt.KeyboardModifier.MetaModifier)

            # Preemptively accept Alt+Tab, Ctrl+Tab, Meta+Tab, F6 so child widgets / shortcuts cannot steal them
            if ((is_alt or is_ctrl or is_meta) and key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)) or key == Qt.Key.Key_F6:
                event.accept()
                return True

            # If switcher overlay is currently visible, also override navigation keys
            if ws and ws.isVisible():
                if key in (
                    Qt.Key.Key_Left, Qt.Key.Key_Up,
                    Qt.Key.Key_Right, Qt.Key.Key_Down,
                    Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space,
                    Qt.Key.Key_Escape, Qt.Key.Key_Tab, Qt.Key.Key_Backtab
                ):
                    event.accept()
                    return True

        elif etype == QEvent.Type.KeyPress:
            key = event.key()
            mods = event.modifiers()
            is_alt = bool(mods & Qt.KeyboardModifier.AltModifier)
            is_ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            is_meta = bool(mods & Qt.KeyboardModifier.MetaModifier)

            # Alt+Tab, Ctrl+Tab (Windows testinde host Alt+Tab'ı yakaladığında), Meta+Tab, F6
            if ((is_alt or is_ctrl or is_meta) and key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)) or key == Qt.Key.Key_F6:
                is_reverse = bool(mods & Qt.KeyboardModifier.ShiftModifier) or (key == Qt.Key.Key_Backtab)
                if ws and ws.isVisible():
                    if is_reverse:
                        ws.cycle_prev()
                    else:
                        ws.cycle_next()
                else:
                    if ws:
                        ws.show_switcher(reverse=is_reverse)
                return True

            # If switcher overlay is visible, intercept switcher navigation keys
            if ws and ws.isVisible():
                if key in (Qt.Key.Key_Left, Qt.Key.Key_Up):
                    ws.cycle_prev()
                    return True
                elif key in (Qt.Key.Key_Right, Qt.Key.Key_Down):
                    ws.cycle_next()
                    return True
                elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                    ws.commit_selection()
                    return True
                elif key == Qt.Key.Key_Escape:
                    ws.cancel()
                    return True

        elif etype == QEvent.Type.KeyRelease:
            key = event.key()
            ws = getattr(self.desktop, "window_switcher", None)
            if ws and ws.isVisible():
                # Only commit selection when a modifier key (Alt, Ctrl, Meta) is released
                released_mod = key in (
                    Qt.Key.Key_Alt, Qt.Key.Key_AltGr,
                    Qt.Key.Key_Control, Qt.Key.Key_Meta
                )
                if released_mod:
                    ws.commit_selection()
                    return True

        return super().eventFilter(watched, event)


class Desktop(QWidget):
    def __init__(self, bridge: ServiceBridge, theme: Theme):
        super().__init__()
        self.bridge = bridge
        self.theme = theme
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
        self.setAttribute(Qt.WidgetAttribute.WA_X11NetWmWindowTypeDesktop, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        # The surface has to be able to become see-through: when the shell is
        # raised for a dock preview (peek), the wallpaper steps aside and the
        # application windows behind this surface have to show through. Must
        # be set before the window is first shown to take effect.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setObjectName("desktop")
        self.setWindowTitle("Vitre Desktop")
        self.setAcceptDrops(True)
        self.setCursor(cursor_service.cursor("arrow"))
        cursor_service.cursor_changed.connect(lambda *args: self.setCursor(cursor_service.cursor("arrow")))
        try:
            from src.vitre_ui.dialogs.tooltip import install_vitre_tooltip_filter
            install_vitre_tooltip_filter(QApplication.instance())
        except Exception:
            pass

        # 1. Background wallpaper (lowest z)
        self.wallpaper = WallpaperLayer(theme, self)
        self.wallpaper.lower()
        from src.vitre_shell.services.wallpaper_service import wallpaper_service
        if wallpaper_service.current_wallpaper:
            self.wallpaper.set_wallpaper(wallpaper_service.current_wallpaper)

        # 2. Desktop shortcuts grid layer
        self.shortcuts = DesktopShortcutsLayer(bridge, theme, self)
        try:
            self.shortcuts.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

        # 2b. Rubber band selection on shortcuts layer (strictly underneath windows & panels)
        self.rubber_band = QRubberBand(QRubberBand.Rectangle, self.shortcuts)
        self._apply_rubber_band_style()
        self.rubber_band.hide()
        self.rubber_band_origin = QPoint()
        self._marquee_active = False
        self._marquee_initial_selected = set()
        self.press_over_button = False

        self.blurred_wallpaper = None
        self._blur_updating = False
        self._blur_last_size = QSize(0, 0)
        self._blur_last_path = ""
        # Faz 0: resize/show sırasında blur'u her karede yeniden üretme;
        # 120ms debounce ile tek üretim (görünüm aynı).
        self._blur_rebuild_timer = QTimer(self)
        self._blur_rebuild_timer.setSingleShot(True)
        self._blur_rebuild_timer.setInterval(120)
        self._blur_rebuild_timer.timeout.connect(self._update_blurred_backdrop)
        self._power_saver_disabled_blur = False
        self._power_saver_disabled_shadows = False
        self._theme_switching = False

        # 3. Overlays & Flyouts
        self.launcher = Launcher(bridge, theme, self)
        # Tam ekran bulanıklık overlay — takvim/hızlı ayarlar/tepsi/bildirimler için (paneller hariç)
        self.blur_overlay = FullscreenBlurOverlay(theme, self)
        self.blur_overlay.hide()
        self.notif_stack = NotificationStack(bridge, theme, self)
        self.osd = VitreOSD(theme, self)
        self.tray_flyout = SystemTrayFlyout(bridge, theme, self)
        self.quick_settings = QuickSettingsFlyout(bridge, theme, self)
        self.calendar = CalendarFlyout(theme, self)
        self.notif_center = NotificationCenterFlyout(bridge, theme, self)

        try:
            bus.subscribe("backdrop_highlight_changed", self._on_backdrop_highlight_changed)
        except Exception:
            pass
        
        # 3b. Fullscreen Lock & Login Screen Overlay
        self.lock_screen_overlay = VitreLockScreen(mode="lock", theme=self.theme, parent=self)
        self.lock_screen_overlay.unlocked.connect(self._on_lock_screen_unlocked)

        # 3b2. Shell Command & IPC Socket Server (Cross-process theme transitions & control)
        self._ipc_socket = None
        self._start_shell_ipc_listener()

        # 3c. Screen Night Light (Blue Light Filter) & HDR Overlay
        from src.vitre_shell.components.night_light import NightLightOverlay
        from src.vitre_shell.services.brightness import brightness_service
        self.night_light_overlay = NightLightOverlay(None)
        self.night_light_overlay.sync_geometry()
        if brightness_service.night_light_enabled:
            self.night_light_overlay.set_temperature(brightness_service.night_light_temp)
            self.night_light_overlay.show()
            self.night_light_overlay.raise_()
        else:
            self.night_light_overlay.hide()
        if brightness_service.hdr_enabled:
            self.night_light_overlay.set_hdr_mode(True)
            self.night_light_overlay.show()
            self.night_light_overlay.raise_()

        # 4. Floating panel(s) & Dock
        self._build_panels()

        # 4b. In-Process ArtanOS Window Manager
        self.window_manager = VitreWindowManager(self)
        self.window_manager.window_opened.connect(lambda aid, c: self._on_window_layer_changed())
        self.window_manager.window_closed.connect(lambda aid: self._update_dock_indicators())
        self.window_manager.window_count_changed.connect(lambda aid, count: self._update_dock_indicators())
        self.window_manager.active_window_changed.connect(lambda aid: self._on_window_active_changed(aid))
        self.window_manager.workspace_changed.connect(self._on_workspace_changed_by_wm)

        # 4c. Alt+Tab Window Switcher Overlay & Global Event Filter
        self.window_switcher = VitreWindowSwitcher(self.theme, self.window_manager, self)
        self._alt_tab_filter = AltTabEventFilter(self)
        QApplication.instance().installEventFilter(self._alt_tab_filter)

        # 4d. GPU Tray Service (vendor logo + live % / °C in panel)
        try:
            from src.vitre_shell.services.gpu_tray_service import get_gpu_tray_service
            self.gpu_tray_service = get_gpu_tray_service(parent=self)
            self.gpu_tray_service.start(interval_ms=2000)
            # Wire panel pill click handlers via bridge (panel already has fallback)
            # No extra wiring needed — panel GpuPill connects via bridge.launch_app
        except Exception as _e:
            self.gpu_tray_service = None

        # 4e. Mail Tray Service (in-process background mail sync & unread pill/tray)
        try:
            from src.vitre_shell.services.mail_tray_service import get_mail_tray_service
            self.mail_tray_service = get_mail_tray_service(parent=self)
            self.mail_tray_service.start(interval_ms=45000)
        except Exception as _e:
            self.mail_tray_service = None

        # Align initial workspace with compositor if available
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            if workspace_service.available():
                comp_ws = workspace_service.active()
                if comp_ws is not None:
                    self.window_manager.active_workspace = comp_ws
                    workspace_service.sync_to(comp_ws)
                else:
                    workspace_service.set_active(self.window_manager.active_workspace)
        except Exception:
            pass

        # Sync top panel workspace index
        if self.top_panel and hasattr(self.top_panel, "workspaces") and self.top_panel.workspaces:
            self.top_panel.workspaces.set_active_index(self.window_manager.active_workspace)

        # Follow workspace switches made outside the shell (compositor
        # keybindings, TAG requests, other clients). The compositor owns the
        # active workspace, so the shell must not assume it is the only writer.
        self._workspace_poll_timer = QTimer(self)
        self._workspace_poll_timer.setInterval(1000)
        self._workspace_poll_timer.timeout.connect(self._poll_compositor_workspace)
        self._workspace_poll_timer.start()

        # Top-level apps run outside the window manager, so their dock running
        # indicators and the focus highlight have to be refreshed by polling
        # the compositor.
        self._toplevel_poll_timer = QTimer(self)
        self._toplevel_poll_timer.setInterval(800)
        self._toplevel_poll_timer.timeout.connect(self._poll_toplevel_apps)
        self._toplevel_poll_timer.start()

        # Shell overlays (flyouts, launcher, Alt+Tab) have to be raised above
        # the application windows; the compositor pushes nothing, so the
        # shell keeps asking it to stay in step with what is on screen.
        self._shell_overlay_timer = QTimer(self)
        self._shell_overlay_timer.setInterval(150)
        self._shell_overlay_timer.timeout.connect(self._reconcile_shell_overlay)
        self._shell_overlay_timer.start()

        # Panel/dock geometry decides how much room a maximized top-level
        # window may use; publish it once the layout settles.
        self._work_area_timer = QTimer(self)
        self._work_area_timer.setInterval(1000)
        self._work_area_timer.timeout.connect(self._publish_work_area)
        self._work_area_timer.start()
        QTimer.singleShot(1200, self._publish_work_area)

        # Override bridge.launch_app with smart in-process launcher
        if self.bridge and hasattr(self.bridge, "launch_app"):
            self._orig_bridge_launch = self.bridge.launch_app
            self.bridge.launch_app = self._smart_launch_app

        # 5. Signal connections
        if self.bridge:
            if hasattr(self.bridge, "snapshot_ready"):
                self.bridge.snapshot_ready.connect(self.on_snapshot)
            if hasattr(self.bridge, "notification_popup"):
                self.bridge.notification_popup.connect(self.notif_stack.add)
                self.bridge.notification_popup.connect(self.notif_center.add_notification)
            if hasattr(self.bridge, "notification_progress_update"):
                self.bridge.notification_progress_update.connect(self.notif_stack.update_progress)
            if hasattr(self.bridge, "notification_dismiss"):
                self.bridge.notification_dismiss.connect(self.notif_stack.remove)
            if hasattr(self.bridge, "osd_show"):
                self.bridge.osd_show.connect(self.osd.show_osd)
        self.notif_center.content_changed.connect(self._sync_notif_center_geometry)
        config.subscribe(self._on_config_changed)
        bus.on("lock_screen", self._on_bus_lock_screen)
        bus.on("notification_fullscreen_changed", lambda val: self._sync_notif_center_geometry())
        bus.on("quick_settings_fullscreen_changed", lambda val: self._sync_quick_settings_geometry())
        bus.on("quick_settings_columns_changed", self._on_quick_settings_columns_changed)
        self._allow_shell_close = False
        bus.on("session_logout", self._on_session_logout)
        bus.on("battery_changed", self._on_battery_changed)
        bus.on("wallpaper_changed", self._on_bus_wallpaper_changed)
        bus.on("night_light_changed", self._on_night_light_changed)
        bus.on("hdr_changed", self._on_hdr_changed)
        bus.on("blur_intensity_changed", self._on_blur_intensity_changed)
        bus.on("blur_enabled_changed", self._on_blur_enabled_changed)
        bus.on("theme_changed", self._on_bus_theme_changed)
        config.subscribe(self._on_config_changed)
        self._config_poll_timer = QTimer(self)
        self._config_poll_timer.timeout.connect(self._poll_config_changes)
        self._config_poll_timer.start(1500)
        bus.on("mail_notification_open", self._on_mail_notification_open)
        bus.on("open_app_requested", lambda aid: self.bridge.launch_app(aid) if (hasattr(self, "bridge") and self.bridge) else None)

        # Notification backends: the shell owns the IPC socket and the
        # org.freedesktop.Notifications D-Bus name. Toplevel apps only connect.
        self._start_notification_backends()

        # 6. Global shortcuts
        QShortcut(QKeySequence("Meta"), self, self.toggle_launcher)
        QShortcut(QKeySequence("Meta+Space"), self, self.toggle_launcher)
        QShortcut(QKeySequence("Meta+L"), self, self.lock_screen)
        QShortcut(QKeySequence("Ctrl+Alt+T"), self, lambda: self.bridge.launch_app("vitre-terminal"))
        QShortcut(QKeySequence("Meta+I"), self, lambda: self.launch_app("vitre-settings"))
        QShortcut(QKeySequence("F1"), self, lambda: self.bridge.launch_app("vitre-quickstart"))

        # 6a. Workspace switching & moving shortcuts (Meta+1..N, Meta+Shift+1..N, Ctrl+Alt(+Shift)+Left/Right)
        from src.vitre_shell.services.workspace_service import workspace_service as _ws_service
        self._workspace_shortcuts = []
        for ws_i in _ws_service.indices():
            for seq, slot in (
                (f"Meta+{ws_i + 1}", lambda idx=ws_i: self.set_workspace(idx)),
                (f"Meta+Shift+{ws_i + 1}", lambda _=False, idx=ws_i: self._move_active_window_to_workspace(idx)),
            ):
                sc = QShortcut(QKeySequence(seq), self, slot, Qt.ApplicationShortcut)
                self._workspace_shortcuts.append(sc)
        QShortcut(QKeySequence("Ctrl+Alt+Left"), self, self._prev_workspace, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Ctrl+Alt+Right"), self, self._next_workspace, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Ctrl+Alt+Shift+Left"), self, self._move_active_window_to_prev_workspace, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Ctrl+Alt+Shift+Right"), self, self._move_active_window_to_next_workspace, Qt.ApplicationShortcut)

        # 6b. Window management & utility shortcuts (Alt+F4, Ctrl+Q, Meta+D, PrintScreen)
        QShortcut(QKeySequence("Alt+F4"), self, self._close_active_window, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Ctrl+Q"), self, self._close_active_window, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Meta+D"), self, self._toggle_show_desktop, Qt.ApplicationShortcut)
        def _take_screenshot():
            self.bridge.play_sound("notification")
            self.bridge.launch_app("vitre-screcorder --mode screenshot")
        QShortcut(QKeySequence("Print"), self, _take_screenshot, Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Shift+Print"), self, lambda: self.bridge.launch_app("vitre-screcorder --area"), Qt.ApplicationShortcut)
        QShortcut(QKeySequence("Ctrl+Print"), self, lambda: self.bridge.launch_app("vitre-screcorder --mode record"), Qt.ApplicationShortcut)
        self.shortcut_f5 = QShortcut(QKeySequence(Qt.Key.Key_F5), self)
        self.shortcut_f5.setContext(Qt.ApplicationShortcut)
        self.shortcut_f5.activated.connect(self._refresh_desktop)

        # 6c. Klavye ses/parlaklık kısayolları — sadece klavyede OSD gösterilir
        for seq in ("VolumeUp", "VolumeDown", "VolumeMute", "MonBrightnessUp", "MonBrightnessDown", "BrightnessUp", "BrightnessDown"):
            try:
                QShortcut(QKeySequence(seq), self, getattr(self, f"_on_{seq.lower()}", lambda: None), Qt.ApplicationShortcut)
            except Exception:
                pass
        # Fallback: Qt.Key_* ile de dene
        try:
            from PySide6.QtCore import Qt as _Qt
            QShortcut(QKeySequence(_Qt.Key_VolumeUp), self, self._on_volumeup, Qt.ApplicationShortcut)
            QShortcut(QKeySequence(_Qt.Key_VolumeDown), self, self._on_volumedown, Qt.ApplicationShortcut)
            QShortcut(QKeySequence(_Qt.Key_VolumeMute), self, self._on_volumemute, Qt.ApplicationShortcut)
            QShortcut(QKeySequence(_Qt.Key_MonBrightnessUp), self, self._on_monbrightnessup, Qt.ApplicationShortcut)
            QShortcut(QKeySequence(_Qt.Key_MonBrightnessDown), self, self._on_monbrightnessdown, Qt.ApplicationShortcut)
        except Exception:
            pass

        # 6d. Alt+Tab / Ctrl+Tab Window Switcher shortcuts
        QShortcut(QKeySequence("Alt+Tab"), self, lambda: self._handle_alt_tab(reverse=False))
        QShortcut(QKeySequence("Alt+Shift+Tab"), self, lambda: self._handle_alt_tab(reverse=True))
        QShortcut(QKeySequence("Ctrl+Tab"), self, lambda: self._handle_alt_tab(reverse=False))
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, lambda: self._handle_alt_tab(reverse=True))
        QShortcut(QKeySequence("F6"), self, lambda: self._handle_alt_tab(reverse=False))
        bus.on("toggle_window_switcher", lambda d=None: self._handle_alt_tab(reverse=False))
        bus.on("desktop_reset", lambda d=None: self._reset_desktop_shortcuts())

        screen = QGuiApplication.primaryScreen() or QApplication.primaryScreen()
        if screen and screen.geometry().width() > 0 and screen.geometry().height() > 0:
            self.resize(screen.size())
        else:
            self.resize(1280, 800)
        self._shell_ready = True

        # Launch enabled autostart applications (vitre-mail background tray, etc.)
        QTimer.singleShot(1500, self._launch_autostart_apps)

        # Restore the persisted keyboard layout once the seat/compositor is ready.
        QTimer.singleShot(0, self._restore_saved_keyboard_layout)

    def _launch_autostart_apps(self):
        """Launches enabled XDG autostart applications (unless disabled)."""
        try:
            from src.vitre_sysman.core.autostart import list_entries
            import subprocess, shutil

            BLOCKED_AUTOSTART = {
                "picom", "compton", "xcompmgr", "arvit", "wayland", "xorg", "x11",
                "gnome-keyring", "gnome-keyring-daemon", "pulseaudio", "pipewire",
                "systemd", "at-spi-bus-launcher", "gdm", "lightdm", "sddm", "xdg-user-dirs-gtk"
            }

            for item in list_entries():
                if item.get("enabled", True) and not item.get("hidden", False):
                    raw_cmd = item.get("exec", "")
                    tokens = [t for t in raw_cmd.split() if not t.startswith("%")]
                    if not tokens:
                        continue
                    prog = tokens[0].lower().strip()
                    if prog in ("vitre-shell", "vitre_shell") or ("main.py" in tokens and "vitre_shell" in " ".join(tokens)):
                        continue
                    if prog in BLOCKED_AUTOSTART or any(b in prog for b in ("picom", "compton", "xcompmgr", "arvit")):
                        continue

                    # Vitre Mail runs in-process via mail_tray_service
                    if prog in ("vitre-mail", "mail") or "vitre_mail" in prog:
                        if hasattr(self, "mail_tray_service") and self.mail_tray_service:
                            self.mail_tray_service.start()
                        continue

                    if hasattr(self, "bridge") and hasattr(self.bridge, "launch_app"):
                        self.bridge.launch_app(" ".join(tokens))
                    elif shutil.which(prog):
                        subprocess.Popen(tokens)
        except Exception:
            pass

    def _build_panels(self):
        panel_mode = self.theme.config.get("panel.mode", "dual")
        dock_enabled = self.theme.config.get("dock.enabled", True)

        self.panels = []
        self.top_panel = None
        self.bottom_panel = None
        self.dock = None

        if panel_mode == "dual":
            # Dual mode: Floating Top bar + Centered floating dock at bottom
            self.top_panel = ShellTopPanel(self.bridge, self.theme, parent=self)
            self.top_panel.open_launcher.connect(self.toggle_launcher)
            self.top_panel.toggle_tray.connect(self.toggle_tray)
            self.top_panel.toggle_quick_settings.connect(self.toggle_quick_settings)
            self.top_panel.toggle_calendar.connect(self.toggle_calendar)
            self.top_panel.toggle_notifications.connect(self.toggle_notifications)
            if hasattr(self.top_panel, "workspaces") and self.top_panel.workspaces:
                self.top_panel.workspaces.workspace_changed.connect(self.set_workspace)
            self.panels.append(self.top_panel)
            if dock_enabled:
                self.dock = Dock(self.bridge, self.theme, parent=self)
        else:
            # Single bottom mode: Floating/centered bottom bar
            self.bottom_panel = ShellBottomPanel(self.bridge, self.theme, parent=self)
            self.bottom_panel.open_launcher.connect(self.toggle_launcher)
            self.bottom_panel.toggle_tray.connect(self.toggle_tray)
            self.bottom_panel.toggle_quick_settings.connect(self.toggle_quick_settings)
            self.bottom_panel.toggle_calendar.connect(self.toggle_calendar)
            self.bottom_panel.toggle_notifications.connect(self.toggle_notifications)
            if hasattr(self.bottom_panel, "workspaces") and self.bottom_panel.workspaces:
                self.bottom_panel.workspaces.workspace_changed.connect(self.set_workspace)
            self.panels.append(self.bottom_panel)

    def _rebuild_panels(self):
        """Rebuilds panels upon panel mode change without restarting."""
        if self.top_panel:
            self.top_panel.deleteLater()
            self.top_panel = None
        if self.bottom_panel:
            self.bottom_panel.deleteLater()
            self.bottom_panel = None
        if self.dock:
            self.dock.deleteLater()
            self.dock = None
        self._build_panels()
        self._layout_floating_widgets()
        is_fs_open = self.is_fullscreen_launcher_active()
        for p in self.panels:
            if p:
                if not is_fs_open:
                    p.show()
                    p.raise_()
                else:
                    p.hide()
        if self.dock:
            dock_enabled = self.theme.config.get("dock.enabled", True)
            if not is_fs_open and dock_enabled:
                self.dock.show()
                self.dock.raise_()
            else:
                self.dock.hide()
        if hasattr(self.bridge, "snapshot"):
            try:
                from src.vitre_shell.services.wallpaper_service import wallpaper_service
                wallpaper_service.reload_from_config()
                snap = self.bridge.snapshot() if callable(self.bridge.snapshot) else getattr(self.bridge, "snapshot", {})
                if snap:
                    self.on_snapshot(snap)
            except Exception:
                pass
        # Desktop shortcut key for Delete
        self.del_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self.del_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.del_shortcut.activated.connect(self._on_desktop_delete_key)

        cur_mode = self.theme.config.get("panel.mode", "dual")
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts._top_reserve = (60 if cur_mode == "dual" else 16)
            if hasattr(self.shortcuts, "snap_buttons_to_grid"):
                self.shortcuts.snap_buttons_to_grid()

        self._update_blurred_backdrop()

    def _on_desktop_delete_key(self):
        """Triggers delete confirmation for selected desktop shortcuts."""
        if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
            return
        if hasattr(self, "shortcuts") and self.shortcuts:
            selected = self.shortcuts.selected_buttons()
            if selected:
                self.shortcuts.remove_shortcut(selected[0])

    def _refresh_desktop(self):
        """Refreshes desktop shortcuts layer."""
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts.load_desktop_items()

    def _reset_desktop_shortcuts(self):
        """Resets desktop shortcuts layout and restores defaults."""
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts.reset_desktop()
        if hasattr(self, "bridge") and self.bridge and hasattr(self.bridge, "show_notification"):
            self.bridge.show_notification({
                "app_name": "ArtanOS",
                "summary": _("Desktop Reset"),
                "body": _("Desktop shortcuts and layout have been reset to defaults."),
                "timeout_ms": 4000
            })

    def _sort_desktop(self, mode: str = "name"):
        """Sorts desktop shortcuts by 'name', 'size', or 'date'."""
        if hasattr(self, "shortcuts") and self.shortcuts:
            if hasattr(self.shortcuts, "sort_shortcuts"):
                self.shortcuts.sort_shortcuts(mode)

    def _set_desktop_icon_size(self, size: int):
        """Sets desktop icon size (36, 44, or 56px) and refreshes shortcuts."""
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.event_bus import bus
        config.set("desktop.iconSize", size)
        config.save()
        if hasattr(self, "shortcuts") and self.shortcuts:
            if hasattr(self.shortcuts, "_on_desktop_icon_size_changed"):
                self.shortcuts._on_desktop_icon_size_changed(size)
        try:
            bus.emit("desktop_icon_size_changed", size)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value: Any):
        """Live reaction to any config modification (from Ayarlar or external)."""
        if self._blur_updating or getattr(self, "_theme_switching", False):
            return
        if key_path == "theme.blurEnabled":
            self._blur_updating = True
            try:
                self.theme.blur = bool(value)
                self.theme.__init__(self.theme.config)
                self._update_blurred_backdrop()
                self._force_repaint_all()
            finally:
                self._blur_updating = False
        elif key_path == "theme.shadowsEnabled":
            self._force_repaint_all()
        elif key_path == "theme.mode":
            target_str = str(value).lower()
            from src.vitre_ui import VitreTheme
            if getattr(self.theme, "mode", "").lower() != target_str and not getattr(self, "_theme_switching", False) and not getattr(VitreTheme, "_is_switching", False):
                self._theme_switching = True
                try:
                    from src.vitre_ui import ThemeMode
                    mode_enum = ThemeMode.LIGHT if target_str == "light" else ThemeMode.DARK
                    new_mode = VitreTheme.set_mode(
                        mode_enum,
                        trigger_pos=QCursor.pos(),
                        animated=True,
                        source_widget=self,
                        sync_config=False
                    )
                    self._on_theme_updated(new_mode)
                finally:
                    self._theme_switching = False
            else:
                self.theme.__init__(self.theme.config)
                self.theme.apply(QApplication.instance())
                self._apply_rubber_band_style()
                if hasattr(self.shortcuts, "update_theme"):
                    self.shortcuts.update_theme()
                for p in self.panels:
                    if hasattr(p, "update_theme"):
                        p.update_theme()
                if hasattr(self.quick_settings, "update_theme"):
                    self.quick_settings.update_theme()
                if hasattr(self, "launcher") and self.launcher and hasattr(self.launcher, "update_theme"):
                    self.launcher.update_theme(self.theme)
                if hasattr(self, "window_manager") and self.window_manager:
                    self.window_manager.update_theme(self.theme)
                self._update_blurred_backdrop()
                self._force_repaint_all()
            try:
                from src.vitre_shell.services.theme_sync import sync_system_theme
                sync_system_theme(str(value).lower())
            except Exception:
                pass
        elif key_path.startswith("theme."):
            self.theme.__init__(self.theme.config)
            self.theme.apply(QApplication.instance())
            self._force_repaint_all()
        elif key_path in ("wallpaper.current", "wallpaper.blurIntensity"):
            if key_path == "wallpaper.current":
                from src.vitre_shell.services.wallpaper_service import wallpaper_service
                # The notified value is the one that just changed on disk.
                # The in-memory service is only refreshed by a reload, so
                # preferring it here would re-apply the previous wallpaper
                # when another process (Settings, Photos) picked a new one.
                reload_changed = False
                try:
                    reload_changed = wallpaper_service.reload_from_config()
                except Exception:
                    pass
                wp = wallpaper_service.current_wallpaper
                if not wp and value:
                    wp = str(value)
                if wp:
                    if reload_changed or wp != getattr(self.wallpaper, "_path", ""):
                        self._apply_wallpaper(wp)
                        return
            self._update_blurred_backdrop()
            self._force_repaint_all()
        elif key_path == "desktop.reset_trigger":
            self._reset_desktop_shortcuts()
        elif key_path == "locale":
            QTimer.singleShot(0, lambda: self._on_language_changed(str(value)))
        elif key_path == "keyboard.layout":
            QTimer.singleShot(0, self._restore_saved_keyboard_layout)
        elif key_path == "theme.iconTheme":
            QTimer.singleShot(0, lambda: self._on_shell_icon_theme_changed(str(value)))
        elif key_path.startswith("desktop."):
            if hasattr(self, "shortcuts") and hasattr(self.shortcuts, "_on_config_changed"):
                self.shortcuts._on_config_changed(key_path, value)
        elif key_path in ("notifications.fullscreen", "notifications.allEvents"):
            self._sync_notif_center_geometry()
        elif key_path in ("quickSettings.fullscreen", "quickSettings.columns"):
            if getattr(self, "quick_settings", None) and key_path == "quickSettings.columns":
                self.quick_settings.set_columns(int(value))
            self._sync_quick_settings_geometry()
        elif key_path == "panel.mode":
            self._rebuild_panels()
        elif key_path in ("panel.dockWidth", "panel.dockFloating", "panel.topFloating", "panel.appAlign", "panel.panelPos", "panel.height", "dock.size", "dock.enabled"):
            self._layout_floating_widgets()
            self._update_blurred_backdrop()
        elif key_path == "panel.showSeconds":
            if self.top_panel and hasattr(self.top_panel, "clock"):
                self.top_panel.clock._tick()
            if self.bottom_panel and hasattr(self.bottom_panel, "clock"):
                self.bottom_panel.clock._tick()
        elif key_path in ("panel.showWorkspaces", "panel.hideWorkspaces"):
            hide_ws = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
            show_ws = not hide_ws
            for p in self.panels:
                if hasattr(p, "workspaces") and p.workspaces:
                    p.workspaces.setVisible(show_ws)
            if self.top_panel and hasattr(self.top_panel, "workspaces") and self.top_panel.workspaces:
                self.top_panel.workspaces.setVisible(show_ws)
            if self.bottom_panel and hasattr(self.bottom_panel, "workspaces") and self.bottom_panel.workspaces:
                self.bottom_panel.workspaces.setVisible(show_ws)
        elif key_path in ("display.nightLight", "display.nightLightTemp"):
            from src.vitre_shell.services.brightness import brightness_service
            brightness_service._on_config_changed(key_path, value)
            self._on_night_light_changed({
                "enabled": brightness_service.night_light_enabled,
                "temperature": brightness_service.night_light_temp
            })
        elif key_path == "display.hdr":
            from src.vitre_shell.services.brightness import brightness_service
            brightness_service._on_config_changed(key_path, value)
            self._on_hdr_changed({"enabled": brightness_service.hdr_enabled})
        try:
            if hasattr(self, "bridge") and self.bridge and hasattr(self, "quick_settings") and self.quick_settings:
                self._last_qs_sig = None
                self.quick_settings.update_state(self.bridge.snapshot())
        except Exception:
            pass
        self._force_repaint_all()

    def _on_language_changed(self, locale_code: str = None) -> None:
        """Dil değiştiğinde masaüstü kısayollarını ve panellerini yeniden çevirir."""
        from src.vitre_shell.core.i18n import set_language
        set_language(locale_code or config.get("locale", "auto"))
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts._on_language_changed(locale_code)
            self.shortcuts.load_desktop_items()
        for p in self.panels:
            if hasattr(p, "update_theme"):
                p.update_theme()
        self.update()

    def _on_shell_icon_theme_changed(self, theme_id: str = None) -> None:
        """Simge teması değiştiğinde shell'deki ikonları yeniden render eder."""
        if not theme_id:
            return
        try:
            from src.vitre_ui.core.svgicons import SvgIconHelper
            SvgIconHelper.set_theme(theme_id)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("icon_theme_changed", theme_id)
        except Exception:
            pass
        if hasattr(self, "shortcuts") and self.shortcuts:
            try:
                self.shortcuts._on_icon_theme_changed(theme_id)
                self.shortcuts.load_desktop_items()
            except Exception:
                pass
        self.update()

    def _apply_system_keyboard(self, layout_id: str) -> bool:
        """Applies the keyboard layout at the OS level (Arvit Wayland or X11)."""
        from src.vitre_shell.services.keyboard import apply_keyboard_layout, xkb_names

        xkb_layout, xkb_variant = xkb_names(layout_id)
        applied = apply_keyboard_layout(layout_id)
        if applied:
            print(
                f"[Shell] Keyboard layout applied: {layout_id} -> {xkb_layout}"
                + (f" variant={xkb_variant}" if xkb_variant else "")
            )
        else:
            print(f"[Shell] Could not apply keyboard layout '{layout_id}'")
        return applied

    def _restore_saved_keyboard_layout(self, attempt: int = 0) -> None:
        """Re-applies the persisted keyboard layout after login/desktop restart."""
        layout_id = str(config.get("keyboard.layout", "") or "").strip()
        if not layout_id:
            return
        if self._apply_system_keyboard(layout_id):
            return
        # Arvit may not have a keyboard on the seat during the very first ticks.
        if attempt < 10:
            QTimer.singleShot(
                350,
                lambda: self._restore_saved_keyboard_layout(attempt + 1),
            )

    def set_workspace(self, ws_idx: int):
        """Switches to the requested workspace (compositor-driven)."""
        if hasattr(self, "window_manager") and self.window_manager:
            self.window_manager.set_workspace(ws_idx)

    def _prev_workspace(self):
        if hasattr(self, "window_manager") and self.window_manager:
            from src.vitre_shell.services.workspace_service import workspace_service
            curr = workspace_service.active()
            if curr is None:
                curr = self.window_manager.active_workspace
            self.set_workspace(curr - 1)

    def _next_workspace(self):
        if hasattr(self, "window_manager") and self.window_manager:
            from src.vitre_shell.services.workspace_service import workspace_service
            curr = workspace_service.active()
            if curr is None:
                curr = self.window_manager.active_workspace
            self.set_workspace(curr + 1)

    def _move_active_window_to_workspace(self, ws_idx: int):
        """Moves the currently active window to workspace ws_idx."""
        if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
            self.window_manager.move_window_to_workspace(self.window_manager.active_window, ws_idx)
            return
        # A focused top-level window is tagged by the compositor.
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            focused = external_windows_service.focused_window(max_age=0.0)
            if focused is not None:
                external_windows_service.move_window_to_workspace(focused.win_id, ws_idx)
                return
        except Exception:
            pass
        # Nothing focused on this workspace: move the app that owns it.
        try:
            for w in self._external_windows(fresh=True):
                if getattr(w, "workspace", 0) == self.window_manager.active_workspace:
                    external_windows_service.move_window_to_workspace(w.win_id, ws_idx)
                    return
        except Exception:
            pass

    def _move_active_window_to_prev_workspace(self):
        """Moves the currently active window to the previous workspace."""
        curr = self.window_manager.active_workspace if self.window_manager else 0
        self._move_active_window_to_workspace(curr - 1)

    def _move_active_window_to_next_workspace(self):
        """Moves the currently active window to the next workspace."""
        curr = self.window_manager.active_workspace if self.window_manager else 0
        self._move_active_window_to_workspace(curr + 1)

    def _close_active_window(self):
        """Closes the currently active window (Alt+F4).

        When nothing is focused this is a no-op: Alt+F4 on an empty desktop
        must never tear down the shell, because the compositor keeps running
        and the user would be left with a black screen and no way back.
        """
        if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
            self.window_manager.active_window.close_window()
            return
        # Apps running as their own top-level window are invisible to the
        # window manager, so Alt+F4 has to reach them through the compositor.
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            focused = external_windows_service.focused_window(max_age=0.0)
            if focused is not None:
                focused.close()
                return
        except Exception:
            pass
        # Nothing to close: leave the desktop running.

    def _handle_alt_tab(self, reverse: bool = False):
        """Toggles or cycles windows in the Alt+Tab switcher."""
        if hasattr(self, "window_switcher") and self.window_switcher:
            if self.window_switcher.isVisible():
                if reverse:
                    self.window_switcher.cycle_prev()
                else:
                    self.window_switcher.cycle_next()
            else:
                self.window_switcher.show_switcher(reverse=reverse)

    def _toggle_show_desktop(self):
        """Toggles minimize all open windows on current workspace to reveal desktop (Meta+D)."""
        if not hasattr(self, "window_manager") or not self.window_manager:
            return
        from src.vitre_shell.window_manager.container import WindowState
        active_ws = self.window_manager.active_workspace
        ws_wins = [
            w for w in self.window_manager.containers
            if getattr(w, "workspace", 0) == active_ws and w.window_state != WindowState.MINIMIZED
        ]
        if ws_wins:
            self._show_desktop_minimized = ws_wins
            for w in ws_wins:
                w.minimize()
            self.window_manager.clear_active_focus()
        else:
            prev = getattr(self, "_show_desktop_minimized", [])
            for w in prev:
                if w in self.window_manager.containers and getattr(w, "workspace", 0) == active_ws:
                    w.show()
                    w.restore()
            self._show_desktop_minimized = []

        # Top-level windows are minimized by the compositor, not by the
        # window manager, so they need their own pass over the same toggle.
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            visible = [w for w in external_windows_service.snapshot()
                       if getattr(w, "workspace", 0) == active_ws and not w.minimized]
            if visible:
                self._show_desktop_minimized_external = [w.win_id for w in visible]
                for w in visible:
                    w.minimize()
            else:
                for win_id in getattr(self, "_show_desktop_minimized_external", []):
                    try:
                        external_windows_service.restore_window(win_id)
                    except Exception:
                        pass
                self._show_desktop_minimized_external = []
        except Exception:
            pass

    def _publish_work_area(self):
        """Tells arvit how much of the screen is actually usable.

        Top-level windows must not be maximized underneath the panels. The
        panels are child widgets of this Desktop surface, so the compositor
        cannot see them and would otherwise size maximized windows to the
        whole output.
        """
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            wm = getattr(self, "window_manager", None)
            if not wm:
                return
            rect = wm.get_safe_work_area()
            if not rect or rect.width() <= 0 or rect.height() <= 0:
                return
            key = (rect.x(), rect.y(), rect.width(), rect.height())
            if key == getattr(self, "_published_work_area", None):
                return
            self._published_work_area = key
            workspace_service.set_work_area(*key)
        except Exception:
            pass

    def _current_active_app_id(self) -> str:
        """App id of whatever has focus, embedded window or compositor window.

        Top-level apps are owned by the compositor, so the window manager's
        active_window is None for them and the dock highlight would never
        move unless we ask arvit who is focused. The answer is the window's
        app id, which covers the shell's own apps and foreign (X11) ones alike.
        """
        wm = getattr(self, "window_manager", None)
        if wm is not None and getattr(wm, "active_window", None) is not None:
            return getattr(wm.active_window, "app_id", "") or ""
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            focused = external_windows_service.focused_window(max_age=0.0)
            if focused is not None:
                return (getattr(focused, "app_id", "")
                        or getattr(focused, "title", "")) or ""
        except Exception:
            pass
        return ""

    def push_shell_overlay(self, owner: str, mode: int = OVERLAY_MENU):
        """Asks the compositor to raise the shell above the applications.

        Panels, dock, flyouts and the Alt+Tab switcher are child widgets of
        the Desktop surface. arvit keeps that surface at the bottom of the
        view stack, so while any of them is open the shell asks for overlay
        mode: the desktop surface comes to the front, which is what makes the
        menu readable at all.

        `OVERLAY_MENU` additionally hides the application windows — the
        launcher, a panel flyout and the switcher are full-screen surfaces.
        `OVERLAY_PEEK` keeps the applications exactly where they are, which is
        what a dock window preview wants: its cards are drawn over the windows
        they preview, the way a taskbar thumbnail strip does.

        Ownership is recorded per owner so overlapping overlays (a flyout
        opening over the launcher, the dock preview under a menu) resolve to
        the strongest mode instead of cancelling each other out.
        """
        owners = getattr(self, "_shell_overlay_owners", None)
        if owners is None:
            owners = {}
            self._shell_overlay_owners = owners
        owners[owner] = int(mode)
        self._apply_shell_overlay()

    request_shell_overlay = push_shell_overlay

    def release_shell_overlay(self, owner: str):
        owners = getattr(self, "_shell_overlay_owners", None)
        if not owners or owner not in owners:
            return
        owners.pop(owner, None)
        self._apply_shell_overlay()

    def _shell_overlay_mode(self) -> int:
        """Strongest mode currently requested by an open shell surface."""
        owners = getattr(self, "_shell_overlay_owners", None) or {}
        if not owners:
            return OVERLAY_OFF
        valid_modes = [int(m) for m in owners.values() if int(m) > 0]
        if not valid_modes:
            return OVERLAY_OFF
        return min(valid_modes)

    def _shell_overlay_needed(self) -> bool:
        """True while any full-screen-ish shell surface is on screen."""
        ws = getattr(self, "window_switcher", None)
        if ws is not None and ws.isVisible():
            return True
        for name in ("launcher", "tray_flyout", "quick_settings",
                     "calendar", "notif_center"):
            w = getattr(self, name, None)
            if w is not None and w.isVisible():
                return True
        return False

    def _apply_shell_overlay(self):
        wanted = self._shell_overlay_mode()
        if wanted == getattr(self, "_shell_overlay_mode_applied", None):
            return
        self._shell_overlay_mode_applied = wanted
        self._set_peek_backdrop(wanted == OVERLAY_PEEK)
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            external_windows_service.set_shell_overlay(wanted)
        except Exception:
            pass

    def _set_peek_backdrop(self, active: bool):
        """Clears the wallpaper while a peek is up.

        The desktop surface is raised above the applications in peek mode so
        the preview popup and the dock draw over them. Leaving the wallpaper
        painted would simply hide the windows the user is peeking at, so the
        backdrop steps aside and the surface's unused pixels stay
        transparent.
        """
        if getattr(self, "_peek_backdrop", None) == active:
            return
        self._peek_backdrop = active
        # Keep wallpaper and shortcuts visible during peek so background does not turn black
        try:
            self.update()
        except Exception:
            pass

    def _reconcile_shell_overlay(self):
        """Keeps overlay mode in step with the widgets that are visible.

        The explicit push/release calls cover the normal paths; this catches
        the ones that show a flyout directly (panel buttons, tray icons) so
        the shell is never left hidden behind an application.
        """
        wanted = self._shell_overlay_needed()
        owners = getattr(self, "_shell_overlay_owners", None)
        if owners is None:
            owners = {}
            self._shell_overlay_owners = owners

        if wanted and "shell-ui" not in owners and "alt-tab" not in owners:
            self.push_shell_overlay("shell-ui", OVERLAY_MENU)
        elif not wanted and "shell-ui" in owners:
            self.release_shell_overlay("shell-ui")

    def _poll_toplevel_apps(self):
        """Refreshes dock indicators and the active-app highlight.

        The compositor is authoritative for the apps that run outside the
        window manager, and it pushes nothing, so this poll is what keeps the
        dock dots and the focus highlight in step with them.
        """
        if not getattr(self, "_shell_ready", False):
            return
        try:
            self._update_dock_indicators(fresh=True)
        except Exception:
            pass
        try:
            self._update_dock_active_app(self._current_active_app_id())
        except Exception:
            pass
        try:
            self._sync_fullscreen_app_chrome()
        except Exception:
            pass
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            if cursor_service.is_animating:
                app_name = getattr(cursor_service, "_app_name", "")
                if app_name:
                    active_aid = self._current_active_app_id()
                    if active_aid and (app_name.lower() in active_aid.lower() or active_aid.lower() in app_name.lower()):
                        cursor_service.stop_app_launch_animation()
                    elif self._external_windows_for(app_name):
                        cursor_service.stop_app_launch_animation()
        except Exception:
            pass
        try:
            self._reconcile_shell_overlay()
        except Exception:
            pass
        try:
            self._poll_external_wallpaper()
        except Exception:
            pass

    def _poll_compositor_workspace(self):
        """Reconciles shell state when the compositor's workspace changed elsewhere."""
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            new_idx = workspace_service.poll()
        except Exception:
            return
        if new_idx is None:
            return
        if not getattr(self, "window_manager", None):
            return
        if new_idx == self.window_manager.active_workspace:
            return

        # Mirror the compositor's authoritative index into the local model and
        # refresh the UI, without re-issuing a switch back to the compositor.
        self.window_manager.active_workspace = new_idx
        self._on_workspace_changed_by_wm(new_idx)

    def _on_workspace_changed_by_wm(self, ws_idx: int):
        """Synchronizes workspace bar buttons across panels, updates dock indicators & active app, and notifies user."""
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            workspace_service.sync_to(ws_idx)
        except Exception:
            pass
        for p in self.panels:
            if hasattr(p, "workspaces") and p.workspaces:
                p.workspaces.set_active_index(ws_idx)
        if self.top_panel and hasattr(self.top_panel, "workspaces") and self.top_panel.workspaces:
            self.top_panel.workspaces.set_active_index(ws_idx)
        if self.bottom_panel and hasattr(self.bottom_panel, "workspaces") and self.bottom_panel.workspaces:
            self.bottom_panel.workspaces.set_active_index(ws_idx)

        # Update dock running indicators and active window highlight for current workspace
        self._update_dock_indicators()
        active_app = (
            self.window_manager.active_window.app_id
            if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window
            else None
        )
        self._update_dock_active_app(active_app)

        # Hide any open dock thumbnail preview
        popup = getattr(self, "_dock_preview_popup", None)
        if popup and popup.isVisible():
            popup.hide()

        # Show notification popup
        if getattr(self, "_shell_ready", False) and self.bridge and hasattr(self.bridge, "show_notification"):
            if config.get("notifications.allEvents", False):
                ws_num = ws_idx + 1
                self.bridge.show_notification({
                    "app_name": "ArtanOS",
                    "summary": _("Workspace Switched"),
                    "body": _("Switched to Workspace {num}").format(num=ws_num),
                    "icon": "layers",
                    "timeout_ms": 4000,
                    "is_setting_change": True,
                })

    def _on_battery_changed(self, data):
        """Auto-disable blur and shadows when power-saver mode is activated.
        Only re-enable them on power-saver exit if they were auto-disabled
        (not if the user manually toggled them off)."""
        if not isinstance(data, dict):
            return
        profile = data.get("profile", "")
        is_saver = (profile == "power-saver")
        current_blur = bool(config.get("theme.blurEnabled", True))
        current_shadows = bool(config.get("theme.shadowsEnabled", True))
        changed = False

        if is_saver:
            if current_blur:
                self._power_saver_disabled_blur = True
                config.set("theme.blurEnabled", False, auto_save=False)
                changed = True
            if current_shadows:
                self._power_saver_disabled_shadows = True
                config.set("theme.shadowsEnabled", False, auto_save=False)
                changed = True
        else:
            if getattr(self, "_power_saver_disabled_blur", False) and not current_blur:
                config.set("theme.blurEnabled", True, auto_save=False)
                changed = True
            if getattr(self, "_power_saver_disabled_shadows", False) and not current_shadows:
                config.set("theme.shadowsEnabled", True, auto_save=False)
                changed = True
            self._power_saver_disabled_blur = False
            self._power_saver_disabled_shadows = False

        if changed:
            self._blur_updating = True
            try:
                config.save()
                self.theme.__init__(self.theme.config)
                self._update_blurred_backdrop()
                self._force_repaint_all()
            finally:
                self._blur_updating = False

    def _force_repaint_all(self):
        """Force repaint on all panels, flyouts, dock and windows after blur changes."""
        for p in self.panels:
            p.update()
        if hasattr(self, "dock") and self.dock:
            self.dock.update()
        if self.tray_flyout.isVisible():
            self.tray_flyout.update()
        if self.quick_settings.isVisible():
            self.quick_settings.update()
        if self.calendar.isVisible():
            self.calendar.update()
        if self.notif_center.isVisible():
            self.notif_center.update()
        if hasattr(self, "launcher") and self.launcher.isVisible():
            self.launcher.update()
        if hasattr(self, "window_manager") and self.window_manager:
            for win in self.window_manager.windows.values():
                win.update()


    def _schedule_blurred_backdrop_update(self, ms: int = 120):
        """Debounce'lu blur üretim zamanlayıcı (resize/show sıcak yolu)."""
        try:
            timer = getattr(self, "_blur_rebuild_timer", None)
            if timer is None:
                self._update_blurred_backdrop()
                return
            timer.setInterval(max(0, int(ms)))
            if timer.isActive():
                timer.stop()
            timer.start()
        except Exception:
            try:
                self._update_blurred_backdrop()
            except Exception:
                pass

    def _update_blurred_backdrop(self):
        """Generates a real Gaussian-blurred (QGraphicsBlurEffect) frosted glass backdrop."""
        blur_enabled = bool(config.get("theme.blurEnabled", True))
        if not blur_enabled:
            self.blurred_wallpaper = None
            return

        # Faz 0: boyut pratikte değişmediyse ve duvar kağıdı aynıysa
        # pahalı yeniden üretimi atla (sürükleme sırasında kritik).
        blur_intensity = SharedBlurProvider.current_intensity()
        try:
            cur_size = self.size()
            last_size = getattr(self, "_blur_last_size", QSize(0, 0))
            if (
                self.blurred_wallpaper is not None
                and not self.blurred_wallpaper.isNull()
                and abs(cur_size.width() - last_size.width()) <= 32
                and abs(cur_size.height() - last_size.height()) <= 32
                and getattr(self.wallpaper, "_path", "") == getattr(self, "_blur_last_path", "")
                and blur_intensity == getattr(self, "_blur_last_intensity", None)
            ):
                return
        except Exception:
            pass

        wp_path = getattr(self.wallpaper, "_path", "")
        if not wp_path or not Path(wp_path).exists():
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            if wallpaper_service.current_wallpaper and Path(wallpaper_service.current_wallpaper).exists():
                wp_path = wallpaper_service.current_wallpaper
                self.wallpaper.set_wallpaper(wp_path)
            else:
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

        # Delegate blur generation to BlurEngine (GPU or CPU backend)
        try:
            from src.vitre_shell.core.blur_engine import blur_engine
            self.blurred_wallpaper = blur_engine.blur(scaled_cropped, intensity=blur_intensity)
        except Exception:
            # Ultimate fallback: simple downscale/upscale if BlurEngine fails to import
            small = scaled_cropped.scaled(
                QSize(max(1, w // 8), max(1, h // 8)),
                Qt.IgnoreAspectRatio, Qt.SmoothTransformation
            )
            self.blurred_wallpaper = small.scaled(QSize(w, h), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        try:
            self._blur_last_size = QSize(w, h)
            self._blur_last_path = wp_path
            self._blur_last_intensity = blur_intensity
        except Exception:
            pass

        try:
            if hasattr(self, "blurred_wallpaper") and self.blurred_wallpaper and not self.blurred_wallpaper.isNull():
                SharedBlurProvider.update_cache(self.blurred_wallpaper, wallpaper_path=wp_path, intensity=blur_intensity)
        except Exception:
            pass

        if hasattr(self, "window_manager") and self.window_manager:
            for win in self.window_manager.windows.values():
                win.update()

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
        if hasattr(self, "launcher") and self.launcher.isVisible():
            self.launcher.update()
            if hasattr(self.launcher, "container") and self.launcher.container:
                self.launcher.container.update()

    def is_fullscreen_launcher_active(self) -> bool:
        """Returns True if the application launcher is active in fullscreen mode."""
        launcher = getattr(self, "launcher", None)
        if not launcher:
            return False
        if getattr(launcher, "_is_closing", False):
            return False
        is_active = launcher.isVisible() or getattr(launcher, "_is_opening", False)
        return bool(is_active and getattr(launcher, "_fullscreen", False))

    def _fullscreen_app_active(self) -> bool:
        """True while the focused compositor window is fullscreen.

        Only out-of-process apps can cover the whole output; embedded windows
        live inside the shell's own surface. The compositor owns the state,
        so this reads it from the same snapshot the dock indicators use.
        """
        wm = getattr(self, "window_manager", None)
        if wm is not None and getattr(wm, "active_window", None) is not None:
            return False
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            return external_windows_service.focused_fullscreen_window() is not None
        except Exception:
            return False

    def _shell_chrome_hidden(self) -> bool:
        """True when the panels and dock have no business being on screen."""
        return (self.is_fullscreen_launcher_active()
                or bool(getattr(self, "_external_fullscreen_active", False)))

    def _sync_fullscreen_app_chrome(self):
        """Hides shell chrome while a fullscreen application owns the output.

        A fullscreen window draws above the desktop surface, so the panels and
        the dock are unreachable behind it. Taking them down keeps the OSD
        placement and the work area honest instead of drawing widgets the user
        cannot see. The state is re-read on every toplevel poll, which also
        brings the chrome back when the app leaves fullscreen on its own (Esc
        in a video player) instead of through the shell.
        """
        active = self._fullscreen_app_active()
        if active == getattr(self, "_external_fullscreen_active", None):
            return
        self._external_fullscreen_active = active
        self._sync_launcher_panels()

    def _sync_launcher_panels(self):
        """Fullscreen launcher veya tam ekran uygulama açıksa panelleri gizle."""
        hidden = self._shell_chrome_hidden()
        changed = False
        for p in getattr(self, "panels", []):
            if p:
                target_vis = not hidden
                if p.isVisible() != target_vis:
                    p.setVisible(target_vis)
                    changed = True
        if getattr(self, "dock", None):
            dock_enabled = self.theme.config.get("dock.enabled", True)
            target_dock_vis = not hidden and dock_enabled
            if self.dock.isVisible() != target_dock_vis:
                self.dock.setVisible(target_dock_vis)
                changed = True
        # Panel gizlendiyse veya geri geldiyse layout'u güncelle
        if changed:
            self._layout_floating_widgets()
        if hidden:
            launcher = getattr(self, "launcher", None)
            if launcher:
                launcher.raise_()

    def _on_backdrop_highlight_changed(self, new_level=None):
        if hasattr(self, "blur_overlay") and self.blur_overlay:
            if hasattr(self.blur_overlay, "_on_highlight_changed"):
                self.blur_overlay._on_highlight_changed(new_level)
            else:
                self.blur_overlay.update()
        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self.launcher.update()

    def _update_background_blur(self):
        """Flyout'lar (takvim/hızlı ayarlar/tepsi/bildirim) açıkken paneller hariç yumuşak blur."""
        launcher = getattr(self, "launcher", None)
        if launcher and launcher.isVisible() and not getattr(launcher, "_is_closing", False):
            if hasattr(self, "blur_overlay"):
                self.blur_overlay.hide()
            return
        any_flyout = any([
            getattr(self, "tray_flyout", None) and self.tray_flyout.isVisible() and not getattr(self.tray_flyout.animator, "is_closing", False),
            getattr(self, "quick_settings", None) and self.quick_settings.isVisible() and not getattr(self.quick_settings.animator, "is_closing", False),
            getattr(self, "calendar", None) and self.calendar.isVisible() and not getattr(self.calendar.animator, "is_closing", False),
            getattr(self, "notif_center", None) and self.notif_center.isVisible() and not getattr(self.notif_center.animator, "is_closing", False),
        ])
        if not hasattr(self, "blur_overlay"):
            return
        if any_flyout:
            self.blur_overlay.setGeometry(self.rect())
            self.blur_overlay.theme = self.theme
            self.blur_overlay.fade_in(200)
            self.wallpaper.lower()
            self.shortcuts.lower()
            self.wallpaper.lower()
            self.blur_overlay.raise_()
            for w in (self.notif_stack, self.osd):
                if w:
                    w.raise_()
            for p in getattr(self, "panels", []):
                if p and p.isVisible():
                    p.raise_()
            if getattr(self, "dock", None) and self.dock.isVisible():
                self.dock.raise_()
            for w in (self.tray_flyout, self.quick_settings, self.calendar, self.notif_center):
                if w and w.isVisible():
                    w.raise_()
            self._raise_night_light_if_active()
            QTimer.singleShot(210, self._raise_night_light_if_active)
        else:
            self.blur_overlay.fade_out(160)
            self._raise_night_light_if_active()
            QTimer.singleShot(170, self._raise_night_light_if_active)

    def raise_notifications(self):
        if hasattr(self, "notif_stack") and self.notif_stack and getattr(self.notif_stack, "cards", None):
            qs = getattr(self, "quick_settings", None)
            if qs and qs.isVisible() and not getattr(getattr(qs, "animator", None), "is_closing", False):
                self.notif_stack.stackUnder(qs)
                qs.raise_()
            else:
                self.notif_stack.raise_()

    def toggle_launcher(self):
        self._hide_flyouts()
        if self.launcher.isVisible():
            if not getattr(self.launcher, "_is_closing", False):
                self.launcher.animate_close()
            else:
                if hasattr(self.launcher, "close_immediate"):
                    self.launcher.close_immediate()
                else:
                    self.launcher.hide()
        else:
            self.launcher.resize(self.size())
            self.launcher._is_opening = True
            self._sync_launcher_panels()
            self.launcher.animate_open()
            self.launcher._is_opening = False
            self.launcher.lower()
            if hasattr(self, "wallpaper") and self.wallpaper:
                self.wallpaper.lower()
            if hasattr(self, "shortcuts") and self.shortcuts:
                self.shortcuts.lower()
                if hasattr(self, "wallpaper") and self.wallpaper:
                    self.wallpaper.lower()
            self.launcher.raise_()
            if not getattr(self.launcher, "_fullscreen", False):
                for p in getattr(self, "panels", []):
                    if p:
                        p.raise_()
                if getattr(self, "dock", None) and self.dock.isVisible():
                    self.dock.raise_()
            for w in (getattr(self, "tray_flyout", None), getattr(self, "quick_settings", None),
                      getattr(self, "calendar", None), getattr(self, "notif_center", None),
                      getattr(self, "notif_stack", None), getattr(self, "osd", None)):
                if w and w.isVisible():
                    w.raise_()
            if getattr(self.launcher, "_fullscreen", False):
                self.launcher.raise_()
            self._raise_night_light_if_active()
            QTimer.singleShot(250, self._raise_night_light_if_active)
        self._update_background_blur()

    # Klavye OSD handler'ları — sadece klavye için show_osd=True
    def _on_volumeup(self):
        cur = getattr(self.bridge, 'snapshot', lambda: {})().get('audio', {}).get('volume', 65) if hasattr(self.bridge, 'snapshot') else 65
        try:
            from src.vitre_shell.services.audio import audio_service
            cur = audio_service.volume
        except Exception:
            pass
        self.bridge.set_volume(min(100, cur + 5), show_osd=True)

    def _on_volumedown(self):
        try:
            from src.vitre_shell.services.audio import audio_service
            cur = audio_service.volume
        except Exception:
            cur = 65
        self.bridge.set_volume(max(0, cur - 5), show_osd=True)

    def _on_volumemute(self):
        self.bridge.toggle_mute(show_osd=True)

    def _on_monbrightnessup(self):
        try:
            from src.vitre_shell.services.brightness import brightness_service
            cur = brightness_service.brightness
        except Exception:
            cur = 75
        self.bridge.set_brightness(min(100, cur + 5), show_osd=True)

    def _on_monbrightnessdown(self):
        try:
            from src.vitre_shell.services.brightness import brightness_service
            cur = brightness_service.brightness
        except Exception:
            cur = 75
        self.bridge.set_brightness(max(5, cur - 5), show_osd=True)

    def _on_brightnessup(self):
        self._on_monbrightnessup()

    def _on_brightnessdown(self):
        self._on_monbrightnessdown()

    def _handle_media_ipc(self, action: str):
        """Runs a global media-key action forwarded by the compositor.

        The compositor intercepts XF86 volume/brightness keys before they
        reach the focused client, so these actions must not depend on the
        shell having keyboard focus.
        """
        if action == "volume_up":
            self._on_volumeup()
        elif action == "volume_down":
            self._on_volumedown()
        elif action == "volume_mute":
            self._on_volumemute()
        elif action == "brightness_up":
            self._on_monbrightnessup()
        elif action == "brightness_down":
            self._on_monbrightnessdown()
        elif action == "mic_mute":
            try:
                from src.vitre_shell.services.audio import audio_service
                audio_service.toggle_input_mute()
            except Exception:
                pass

    def toggle_tray(self):
        if self.tray_flyout.isVisible() and not getattr(self.tray_flyout.animator, "is_closing", False):
            slide = -12 if self.top_panel else 12
            self.tray_flyout.animate_hide(end_pos=QPoint(self.tray_flyout.x(), self.tray_flyout.y() + slide))
            self._set_tray_icon_open(False)
        else:
            self._hide_flyouts(except_flyout=self.tray_flyout)
            target = self.top_panel if self.top_panel else self.bottom_panel
            if target and hasattr(target, "tray_btn"):
                pos = target.tray_btn.mapTo(self, QPoint(0, 0))
                btn_w = max(32, target.tray_btn.width())
                x = pos.x() + (btn_w - self.tray_flyout.width()) // 2
                y = target.geometry().bottom() + 8 if self.top_panel else target.geometry().top() - self.tray_flyout.height() - 8
            else:
                x = self.width() - self.tray_flyout.width() - 12
                y = 60
            x = max(8, min(self.width() - self.tray_flyout.width() - 8, x))
            start_y = y - 12 if self.top_panel else y + 12
            self.tray_flyout.animate_show(QPoint(x, start_y), QPoint(x, y))
            self._set_tray_icon_open(True)
        self._update_background_blur()

    def _calculate_quick_settings_geometry(self):
        """Computes (x, y, w, h) for quick settings flyout based on fullscreen config, columns, and panel mode."""
        is_fullscreen = bool(config.get("quickSettings.fullscreen", False))
        cols = int(config.get("quickSettings.columns", 2))
        self.quick_settings.set_columns(cols)

        top_limit, bottom_limit = self._get_flyout_vertical_bounds()
        max_h = max(240, bottom_limit - top_limit)

        if is_fullscreen:
            target_h = max_h
        else:
            target_h = self.quick_settings.calculate_height(max_h)

        w = self.quick_settings.width()
        target = self.top_panel if self.top_panel else self.bottom_panel
        if target and hasattr(target, "status_pill"):
            pos = target.status_pill.mapTo(self, QPoint(0, 0))
            pill_w = max(40, target.status_pill.width())
            x = pos.x() + (pill_w - w) // 2
        else:
            x = self.width() - w - 12

        x = max(8, min(self.width() - w - 8, x))

        if self.top_panel:
            y = top_limit
        else:
            y = bottom_limit - target_h

        return x, y, w, target_h

    def _sync_quick_settings_geometry(self):
        if not getattr(self, "quick_settings", None) or not self.quick_settings.isVisible():
            return
        if getattr(self.quick_settings.animator, "is_closing", False):
            return
        x, y, w, h = self._calculate_quick_settings_geometry()
        self.quick_settings.setFixedSize(w, h)
        self.quick_settings.move(x, y)
        if hasattr(self.quick_settings, "_ensure_bottom_anchored"):
            self.quick_settings._ensure_bottom_anchored()
        self.quick_settings.update()

    def _on_quick_settings_columns_changed(self, cols: int):
        if getattr(self, "quick_settings", None):
            self.quick_settings.set_columns(int(cols))
            self._sync_quick_settings_geometry()

    def toggle_quick_settings(self):
        if self.quick_settings.isVisible() and not getattr(self.quick_settings.animator, "is_closing", False):
            slide = -12 if self.top_panel else 12
            self.quick_settings.animate_hide(end_pos=QPoint(self.quick_settings.x(), self.quick_settings.y() + slide))
            self._set_quick_settings_icon_open(False)
        else:
            self._hide_flyouts(except_flyout=self.quick_settings)
            try:
                config.check_for_external_changes()
                if hasattr(self, "bridge") and self.bridge:
                    self._last_qs_sig = None
                    self.quick_settings.update_state(self.bridge.snapshot())
            except Exception:
                pass
            x, y, w, h = self._calculate_quick_settings_geometry()
            self.quick_settings.setFixedSize(w, h)
            if hasattr(self.quick_settings, "_ensure_bottom_anchored"):
                self.quick_settings._ensure_bottom_anchored()
            start_y = y - 12 if self.top_panel else y + 12
            self.quick_settings.animate_show(QPoint(x, start_y), QPoint(x, y))
            self._set_quick_settings_icon_open(True)
        self._update_background_blur()

    def toggle_calendar(self):
        if self.calendar.isVisible() and not getattr(self.calendar.animator, "is_closing", False):
            slide = -12 if self.top_panel else 12
            self.calendar.animate_hide(end_pos=QPoint(self.calendar.x(), self.calendar.y() + slide))
            self._set_clock_open(False)
        else:
            self._hide_flyouts(except_flyout=self.calendar)
            target = self.top_panel if self.top_panel else self.bottom_panel
            if target and hasattr(target, "clock"):
                pos = target.clock.mapTo(self, QPoint(0, 0))
                x = max(8, min(self.width() - self.calendar.width() - 8, pos.x() + (target.clock.width() - self.calendar.width()) // 2))
                y = target.geometry().bottom() + 8 if self.top_panel else target.geometry().top() - self.calendar.height() - 8
            else:
                x = (self.width() - self.calendar.width()) // 2
                y = 60
            start_y = y - 12 if self.top_panel else y + 12
            self.calendar.animate_show(QPoint(x, start_y), QPoint(x, y))
            self._set_clock_open(True)
        self._update_background_blur()

    def _get_flyout_vertical_bounds(self):
        """Returns (top_limit, bottom_limit) for flyouts based on single/dual panel modes."""
        top_limit = (self.top_panel.geometry().bottom() + 8) if self.top_panel else 8
        if self.bottom_panel:
            bottom_limit = self.bottom_panel.geometry().top() - 8
        elif getattr(self, "dock", None) and self.dock.isVisible():
            dock_geo = self.dock.geometry()
            if dock_geo.right() >= (self.width() - 400):
                bottom_limit = dock_geo.top() - 8
            else:
                bottom_limit = self.height() - 8
        else:
            bottom_limit = self.height() - 8
        return top_limit, bottom_limit

    def _calculate_notif_center_geometry(self):
        """Computes (x, y, w, h) for notification center based on fullscreen config and mode."""
        is_fullscreen = bool(config.get("notifications.fullscreen", False))
        top_limit, bottom_limit = self._get_flyout_vertical_bounds()
        max_h = max(160, bottom_limit - top_limit)

        if is_fullscreen:
            target_h = max_h
        else:
            target_h = self.notif_center.calculate_height(max_h)

        w = self.notif_center.width()
        target = self.top_panel if self.top_panel else self.bottom_panel
        if target and hasattr(target, "notif_btn"):
            pos = target.notif_btn.mapTo(self, QPoint(0, 0))
            if self.bottom_panel:
                # Alt panel modunda bildirim butonunu ortalar
                btn_w = max(32, target.notif_btn.width())
                x = pos.x() + (btn_w - w) // 2
            else:
                x = min(self.width() - w - 8, max(8, pos.x() - 320))
        else:
            x = self.width() - w - 12

        x = max(8, min(self.width() - w - 8, x))

        if self.top_panel:
            y = top_limit
        else:
            y = bottom_limit - target_h

        return x, y, w, target_h

    def _sync_notif_center_geometry(self):
        if not getattr(self, "notif_center", None) or not self.notif_center.isVisible():
            return
        if getattr(self.notif_center.animator, "is_closing", False):
            return
        x, y, w, h = self._calculate_notif_center_geometry()
        self.notif_center.setFixedSize(w, h)
        self.notif_center.move(x, y)
        self.notif_center.update()

    def toggle_notifications(self):
        if self.notif_center.isVisible() and not getattr(self.notif_center.animator, "is_closing", False):
            slide = -12 if self.top_panel else 12
            self.notif_center.animate_hide(end_pos=QPoint(self.notif_center.x(), self.notif_center.y() + slide))
            self._set_notif_icon_open(False)
        else:
            self._hide_flyouts(except_flyout=self.notif_center)
            x, y, w, h = self._calculate_notif_center_geometry()
            self.notif_center.setFixedSize(w, h)
            start_y = y - 12 if self.top_panel else y + 12
            self.notif_center.animate_show(QPoint(x, start_y), QPoint(x, y))
            self._set_notif_icon_open(True)
        self._update_background_blur()

    def _set_tray_icon_open(self, is_open: bool):
        for p in self.panels:
            if hasattr(p, "tray_btn"):
                p.tray_btn.set_open(is_open)

    def _set_quick_settings_icon_open(self, is_open: bool):
        for p in self.panels:
            if hasattr(p, "status_pill") and hasattr(p.status_pill, "set_open"):
                p.status_pill.set_open(is_open)

    def _set_notif_icon_open(self, is_open: bool):
        for p in getattr(self, "panels", []):
            if hasattr(p, "notif_btn") and hasattr(p.notif_btn, "set_active"):
                p.notif_btn.set_active(is_open)

    def _set_clock_open(self, is_open: bool):
        for p in getattr(self, "panels", []):
            if hasattr(p, "clock") and hasattr(p.clock, "set_active"):
                p.clock.set_active(is_open)

    def _hide_flyouts(self, except_flyout=None, animated=True):
        flyouts = [
            getattr(self, "tray_flyout", None),
            getattr(self, "quick_settings", None),
            getattr(self, "calendar", None),
            getattr(self, "notif_center", None),
        ]
        slide = -12 if getattr(self, "top_panel", None) else 12
        for f in flyouts:
            if f is not None and f != except_flyout and f.isVisible():
                if animated and hasattr(f, "animate_hide"):
                    f.animate_hide(end_pos=QPoint(f.x(), f.y() + slide))
                else:
                    f.hide()
        if except_flyout != getattr(self, "tray_flyout", None):
            self._set_tray_icon_open(False)
        if except_flyout != getattr(self, "quick_settings", None):
            self._set_quick_settings_icon_open(False)
        if except_flyout != getattr(self, "calendar", None):
            self._set_clock_open(False)
        if except_flyout != getattr(self, "notif_center", None):
            self._set_notif_icon_open(False)
        self._update_background_blur()

    def _hide_flyouts_and_launcher(self):
        """Hides all active flyouts and closes launcher smoothly on desktop background click."""
        self._hide_flyouts()
        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            if not getattr(self.launcher, "_is_closing", False):
                self.launcher.animate_close()

    def _apply_rubber_band_style(self):
        self.rubber_band.setStyleSheet("""
            QRubberBand {
                border: 1.5px solid rgba(0, 120, 215, 0.85);
                background-color: rgba(0, 120, 215, 0.22);
                border-radius: 3px;
            }
        """)

    def set_theme(self, target_mode, trigger_pos=None, force_animate: bool = False):
        if getattr(self, "_theme_switching", False):
            return
        if isinstance(trigger_pos, bool) or trigger_pos is None:
            trigger_pos = QCursor.pos()

        target_str = str(target_mode.value if hasattr(target_mode, "value") else target_mode).lower()
        if not force_animate and getattr(self.theme, "mode", "").lower() == target_str:
            return

        self._theme_switching = True
        try:
            from src.vitre_ui import VitreTheme, ThemeMode
            mode_enum = ThemeMode.LIGHT if target_str == "light" else ThemeMode.DARK
            new_mode = VitreTheme.set_mode(
                mode_enum,
                trigger_pos=trigger_pos,
                animated=True,
                source_widget=self,
                sync_config=True
            )
            self._on_theme_updated(new_mode)
        finally:
            self._theme_switching = False

    def toggle_theme(self, trigger_pos=None):
        target = "light" if getattr(self.theme, "mode", "dark") == "dark" else "dark"
        self.set_theme(target, trigger_pos=trigger_pos, force_animate=True)

    def _on_theme_updated(self, new_mode=None):
        mode_val = str(new_mode.value if hasattr(new_mode, "value") else (new_mode or self.theme.mode)).lower()
        self.theme.mode = mode_val
        self._apply_rubber_band_style()
        if hasattr(self.shortcuts, "update_theme"):
            self.shortcuts.theme = self.theme
            self.shortcuts.update_theme()
        self._last_panel_sig = None
        self._last_qs_sig = None
        for p in self.panels:
            if hasattr(p, "update_theme"):
                p.theme = self.theme
                p.update_theme()
        if hasattr(self.quick_settings, "update_theme"):
            self.quick_settings.theme = self.theme
            self.quick_settings.update_theme()
        if self.tray_flyout:
            self.tray_flyout.update()
        if self.calendar:
            if hasattr(self.calendar, "update_theme"):
                self.calendar.theme = self.theme
                self.calendar.update_theme(self.theme)
            else:
                self.calendar.update()
        if self.notif_center:
            if hasattr(self.notif_center, "update_theme"):
                self.notif_center.theme = self.theme
                self.notif_center.update_theme(self.theme)
            else:
                self.notif_center.update()
        if hasattr(self, "notif_stack") and self.notif_stack:
            if hasattr(self.notif_stack, "update_theme"):
                self.notif_stack.theme = self.theme
                self.notif_stack.update_theme(self.theme)
        if hasattr(self, "launcher") and self.launcher and hasattr(self.launcher, "update_theme"):
            self.launcher.update_theme(self.theme)
        if hasattr(self, "blur_overlay") and self.blur_overlay:
            if hasattr(self.blur_overlay, "update_theme"):
                self.blur_overlay.update_theme(self.theme)
            else:
                self.blur_overlay.theme = self.theme
                self.blur_overlay.update()
        if hasattr(self, "window_manager") and self.window_manager:
            self.window_manager.update_theme(self.theme)
        if hasattr(self, "window_switcher") and self.window_switcher:
            self.window_switcher.update_theme(self.theme)
        self.update()

    def toggle_panel_mode(self):
        cur_mode = self.theme.config.get("panel.mode", "dual")
        new_mode = "bottom" if cur_mode == "dual" else "dual"
        self.theme.config.set("panel.mode", new_mode)
        # Panel geometry is about to change; let the compositor resize
        # maximized windows against the new work area afterwards.
        self._published_work_area = None
        if self.top_panel:
            self.top_panel.deleteLater()
            self.top_panel = None
        if self.bottom_panel:
            self.bottom_panel.deleteLater()
            self.bottom_panel = None
        if self.dock:
            self.dock.deleteLater()
            self.dock = None
        self._build_panels()
        self._layout_floating_widgets()
        is_fs_open = self.is_fullscreen_launcher_active()
        for p in self.panels:
            if p:
                if not is_fs_open:
                    p.show()
                    p.raise_()
                else:
                    p.hide()
        if self.dock:
            dock_enabled = self.theme.config.get("dock.enabled", True)
            if not is_fs_open and dock_enabled:
                self.dock.show()
                self.dock.raise_()
            else:
                self.dock.hide()
        if hasattr(self.bridge, "snapshot"):
            try:
                from src.vitre_shell.services.wallpaper_service import wallpaper_service
                wallpaper_service.reload_from_config()
                snap = self.bridge.snapshot() if callable(self.bridge.snapshot) else getattr(self.bridge, "snapshot", {})
                if snap:
                    self.on_snapshot(snap)
            except Exception:
                pass
        if hasattr(self, "launcher") and self.launcher:
            self.launcher._update_container_geometry()
        self._update_blurred_backdrop()
        self._update_background_blur()

        # Izgaraya hizala: update desktop shortcuts top reserve & snap to grid
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts._top_reserve = (60 if new_mode == "dual" else 16)
            if hasattr(self.shortcuts, "snap_buttons_to_grid"):
                self.shortcuts.snap_buttons_to_grid()

    def show_desktop_context_menu(self, global_pos: QPoint, target_pos: Optional[QPoint] = None):
        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self.launcher.animate_close()
            return
        self._hide_flyouts()
        if hasattr(self, "window_manager") and self.window_manager:
            self.window_manager.clear_active_focus()

        if target_pos is None:
            if hasattr(self, "shortcuts") and self.shortcuts:
                target_pos = self.shortcuts.mapFromGlobal(global_pos)
            else:
                target_pos = self.mapFromGlobal(global_pos)

        self._last_context_pos = target_pos
        if hasattr(self, "shortcuts") and self.shortcuts:
            self.shortcuts._last_context_pos = target_pos

        menu = VitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        # 1. [Yeni Klasör] [Yeni Metin Belgesi] [Yenile]
        menu.add_action(_("New Folder"), lambda: self._create_desktop_folder(target_pos), icon_name="folder_plus")
        menu.add_action(_("New Text Document"), lambda: self._create_desktop_doc(target_pos), icon_name="file_plus")
        try:
            from src.vitre_files.core import clipboard
            if clipboard.has_items() and hasattr(self, "shortcuts") and hasattr(self.shortcuts, "_action_paste"):
                menu.add_action(_("Paste (Ctrl+V)"), lambda: self.shortcuts._action_paste(target_pos), icon_name="clipboard")
        except Exception:
            pass

        menu.add_action(_("Refresh"), self._refresh_desktop, icon_name="refresh", shortcut="F5")

        # --hr--
        menu.addSeparator()

        # 2. Submenus
        from src.vitre_shell.core.config import config

        # 2.1 [[Sıralama]->[Alfabedik, Boyut, Tarih]]
        cur_sort = config.get("desktop.sort_mode", "name")
        sort_menu = menu.add_submenu(_("Sort By"), icon_name="list")
        sort_menu.add_action(
            _("Alphabetical"),
            lambda: self._sort_desktop("name"),
            checkable=True,
            checked=(cur_sort == "name"),
        )
        sort_menu.add_action(
            _("Size"),
            lambda: self._sort_desktop("size"),
            checkable=True,
            checked=(cur_sort == "size"),
        )
        sort_menu.add_action(
            _("Date"),
            lambda: self._sort_desktop("date"),
            checkable=True,
            checked=(cur_sort == "date"),
        )

        # 2.2 [[Simge Boyutu]->[Büyük, Orta, Küçük]]
        cur_size = int(config.get("desktop.iconSize", 44))
        size_menu = menu.add_submenu(_("Icon Size"), icon_name="grid")
        size_menu.add_action(
            _("Large"),
            lambda: self._set_desktop_icon_size(56),
            checkable=True,
            checked=(cur_size >= 56),
        )
        size_menu.add_action(
            _("Medium"),
            lambda: self._set_desktop_icon_size(44),
            checkable=True,
            checked=(37 <= cur_size <= 55),
        )
        size_menu.add_action(
            _("Small"),
            lambda: self._set_desktop_icon_size(36),
            checkable=True,
            checked=(cur_size <= 36),
        )

        # 2.3 [[Masaüstü]->[Izgaraya Hizala, Masaüstü Düzenini Sıfırla]]
        desktop_menu = menu.add_submenu(_("Desktop"), icon_name="display")
        desktop_menu.add_action(
            _("Align to Grid"),
            lambda: self.shortcuts.snap_buttons_to_grid() if hasattr(self, "shortcuts") and self.shortcuts else None,
            icon_name="grid",
        )
        desktop_menu.add_action(
            _("Reset Desktop Layout"),
            self._reset_desktop_shortcuts,
            icon_name="layout",
        )

        # 2.4 [[Görünüm]->[Aydınlık/Koyu Tema, Tek/Çift Panel modu]]
        appearance_menu = menu.add_submenu(_("Appearance"), icon_name="palette")
        theme_label = _("Switch to Light Theme") if self.theme.mode == "dark" else _("Switch to Dark Theme")
        theme_icon = "sun" if self.theme.mode == "dark" else "moon"
        appearance_menu.add_action(theme_label, lambda *a: self.toggle_theme(global_pos or QCursor.pos()), icon_name=theme_icon)

        is_dual = (self.theme.config.get("panel.mode", "dual") == "dual")
        panel_label = _("Switch to Single Bottom Bar") if is_dual else _("Switch to Dual Bars")
        appearance_menu.add_action(panel_label, self.toggle_panel_mode, icon_name="layout")

        # --hr--
        menu.addSeparator()

        # 3. [Dosya Yöneticisi] [Uçbirimi Aç] [Ayarlar]
        menu.add_action(_("File Manager"), lambda: self.bridge.launch_app("vitre-files"), icon_name="folder")
        menu.add_action(_("Open Terminal"), lambda: self.bridge.launch_app("vitre-terminal"), icon_name="terminal")
        menu.add_action(_("Settings"), lambda: self.bridge.launch_app("vitre-settings"), icon_name="settings")

        menu.exec(global_pos)

    def show_session_menu(self, global_pos: QPoint):
        self._hide_flyouts()
        menu = VitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        menu.add_action(_("Suspend"), lambda: self.bridge.power_action("suspend"), icon_name="moon")
        menu.add_action(_("Restart"), lambda: self.bridge.power_action("reboot"), icon_name="refresh")
        menu.add_action(_("Shut Down"), lambda: self.bridge.power_action("poweroff"), icon_name="power")
        menu.addSeparator()
        menu.add_action(_("Lock Screen"), lambda: self.bridge.power_action("lock"), icon_name="lock")
        menu.add_action(_("Switch User"), lambda: self.bridge.power_action("switch_user"), icon_name="user")
        menu.add_action(_("Log Out"), lambda: self.bridge.power_action("logout"), icon_name="log_out")
        menu.exec(global_pos)

    def _smart_launch_app(self, app_id_or_exec: str, as_admin: bool = False) -> bool:
        """Routes ArtanOS apps to their host: top-level process or embedded window."""
        from src.vitre_shell.services.cursor_service import cursor_service
        cursor_service.start_app_launch_animation(duration_ms=6000, app_name=app_id_or_exec)
        QApplication.processEvents()

        # Screen recorder is always hosted in-process as the desktop HUD bar
        clean_app_id = (app_id_or_exec or "").strip().lower()
        is_recorder = any(r in clean_app_id for r in ("vitre-screcorder", "vitre-scsaver", "screcorder", "scsaver"))
        if not is_recorder:
            try:
                from src.vitre_shell.services import toplevel_apps
                if toplevel_apps.is_toplevel_app(app_id_or_exec):
                    import shlex
                    try:
                        tokens = shlex.split(str(app_id_or_exec), posix=(sys.platform != "win32"))
                    except Exception:
                        tokens = str(app_id_or_exec).split()
                    extra = [a.strip("'\"") for a in tokens[1:] if not a.startswith("%")]
                    if toplevel_apps.launch(app_id_or_exec, extra, as_admin=as_admin):
                        return True
            except Exception:
                pass

        if self.launch_app(app_id_or_exec, as_admin=as_admin):
            return True
        return self._orig_bridge_launch(app_id_or_exec, as_admin=as_admin)

    def open_settings_app_info(self, app_id: str):
        """Navigates to Settings > Applications > App Detail for the given app_id."""
        clean_id = (app_id or "").replace(".desktop", "").strip()
        from src.vitre_settings import create_settings_widget, SettingsContentWidget, SettingsWindow
        from src.vitre_shell.window_manager.manager import WindowState
        from src.vitre_shell.core.event_bus import bus

        existing_windows = self.window_manager.get_windows_for_app("vitre-settings")
        if existing_windows:
            container = existing_windows[-1]
            if getattr(container, "workspace", 0) != self.window_manager.active_workspace:
                self.window_manager.set_workspace(getattr(container, "workspace", 0))
            if container.window_state == WindowState.MINIMIZED:
                container.show()
                container.restore()
            self.window_manager.activate_window(container)
            content = getattr(container, "content_widget", None) or getattr(container, "_content_widget", None)
            if content and hasattr(content, "open_app_detail"):
                content.open_app_detail(clean_id)
            bus.emit("open_settings_app", clean_id)
            return container

        for top in QApplication.topLevelWidgets():
            if isinstance(top, SettingsWindow):
                top.show()
                top.raise_()
                top.activateWindow()
                top.open_app_detail(clean_id)
                bus.emit("open_settings_app", clean_id)
                return top
            content = top.findChild(SettingsContentWidget)
            if content:
                top.show()
                top.raise_()
                top.activateWindow()
                content.open_app_detail(clean_id)
                bus.emit("open_settings_app", clean_id)
                return top

        # Settings normally runs as its own Wayland process (a toplevel app).
        # Re-launching it with args goes through its SingleInstanceGuard, which
        # forwards the deep-link to the already running Settings window.
        if self._external_windows_for("vitre-settings"):
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                if apps_manager.launch(f"vitre-settings -t apps --app {clean_id}"):
                    bus.emit("open_settings_app", clean_id)
                    return None
            except Exception as exc:
                logger.debug(f"Settings deep-link IPC failed: {exc}")

        container = self.window_manager.open_app(
            app_id="vitre-settings",
            title=f"{_('Settings')} - {_('Control Center')}",
            content_factory=lambda: create_settings_widget(start_tab="apps", app_id=clean_id),
            icon_name="settings",
            initial_size=QSize(1240, 720)
        )
        content = getattr(container, "content_widget", None) or getattr(container, "_content_widget", None)
        if content and hasattr(content, "open_app_detail"):
            content.open_app_detail(clean_id)
        bus.emit("open_settings_app", clean_id)
        return container

    def launch_app(self, app_id_or_exec: str, force_new: bool = False, as_admin: bool = False) -> bool:
        """Launches or focuses desktop applications via Wayland toplevel processes."""
        from src.vitre_shell.services.cursor_service import cursor_service
        already_animating = cursor_service.is_animating
        if not already_animating:
            cursor_service.start_app_launch_animation(duration_ms=6000, app_name=app_id_or_exec)
            QApplication.processEvents()

        clean_id = (app_id_or_exec or "").strip().lower()

        # Standard Top-Level Native Applications (Wayland Toplevel Process)
        try:
            from src.vitre_shell.services import toplevel_apps
            if toplevel_apps.is_toplevel_app(app_id_or_exec):
                import shlex
                try:
                    tokens = shlex.split(str(app_id_or_exec), posix=(sys.platform != "win32"))
                except Exception:
                    tokens = str(app_id_or_exec).split()
                extra = [a.strip("'\"") for a in tokens[1:] if not a.startswith("%")]
                return toplevel_apps.launch(app_id_or_exec, extra, as_admin=as_admin)
        except Exception as exc:
            logger.error(f"Failed to launch toplevel app {app_id_or_exec}: {exc}")

        # External applications launched via desktop bridge
        try:
            if hasattr(self, "_orig_bridge_launch") and self._orig_bridge_launch:
                return bool(self._orig_bridge_launch(app_id_or_exec, as_admin=as_admin))
            if hasattr(self, "bridge") and self.bridge:
                return bool(self.bridge.launch_app(app_id_or_exec, as_admin=as_admin))
        except Exception:
            pass

        if not already_animating:
            cursor_service.stop_app_launch_animation()
        return False

    def _external_windows_for(self, app_id: str) -> list:
        """Compositor windows belonging to an app id (its own or a class name)."""
        wl = (app_id or "").strip().lower()
        if not wl:
            return []
        wl_clean = wl.replace(".desktop", "").replace("org.gnome.", "")
        out = []
        for w in self._external_windows(fresh=True):
            cand = " ".join(filter(None, (
                (getattr(w, "app_id", "") or "").lower(),
                (getattr(w, "title", "") or "").lower(),
            )))
            cand_clean = cand.replace(".desktop", "").replace("org.gnome.", "")
            if (wl_clean in cand_clean or cand_clean.split(" ")[0] in wl_clean or
                ("files" in wl_clean and "files" in cand_clean) or
                ("settings" in wl_clean and "settings" in cand_clean) or
                ("store" in wl_clean and "store" in cand_clean) or
                ("calculator" in wl_clean and "calculator" in cand_clean) or
                ("debinstaller" in wl_clean and "debinstaller" in cand_clean) or
                ("sysman" in wl_clean and "sysman" in cand_clean)):
                out.append(w)
        return out

    def _is_app_active(self, app_id: str) -> bool:
        clean = (app_id or "").strip().lower()
        if not clean:
            return False

        # 1. External windows: check if any matching window is focused and not minimized
        ext_wins = self._external_windows_for(app_id)
        if ext_wins:
            for w in ext_wins:
                if getattr(w, "minimized", False):
                    continue
                if getattr(w, "focused", False):
                    return True

        # 2. In-process window manager
        wm = getattr(self, "window_manager", None)
        if wm and getattr(wm, "active_window", None):
            act_win = wm.active_window
            from src.vitre_shell.window_manager.container import WindowState
            if getattr(act_win, "window_state", None) != WindowState.MINIMIZED:
                act_aid = (getattr(act_win, "app_id", "") or "").lower()
                if clean in act_aid or act_aid in clean:
                    return True

        # 3. Fallback to current active app ID or dock button state or _last_active_app_id
        last_act = getattr(self, "_last_active_app_id", None)
        if last_act and (clean in last_act.lower() or last_act.lower() in clean):
            return True

        curr = self._current_active_app_id()
        if curr and (clean in curr.lower() or curr.lower() in clean):
            return True

        for host in self._dock_hosts():
            for btn_id, btn in getattr(host, "app_buttons", {}).items():
                if is_widget_valid(btn) and hasattr(btn, "_matches_app") and btn._matches_app(clean):
                    if getattr(btn, "_is_active", False):
                        return True

        return False

    def _set_app_active(self, app_id: str, active: bool):
        clean = (app_id or "").strip().lower()
        if active:
            self._last_active_app_id = app_id
        elif getattr(self, "_last_active_app_id", None) == app_id:
            self._last_active_app_id = None

        for host in self._dock_hosts():
            for btn_id, btn in getattr(host, "app_buttons", {}).items():
                if is_widget_valid(btn) and hasattr(btn, "_matches_app") and btn._matches_app(clean):
                    try:
                        btn.set_active_app(active)
                        btn._is_active_at_press = active
                    except Exception:
                        pass

    def _toggle_external_window(self, app_id: str, was_active: Optional[bool] = None) -> bool:
        """Toggles a compositor-owned window:
        - 2 or more windows: cycle through them in order.
        - 1 window: if active / in foreground -> minimize; if in background/minimized -> activate.
        """
        found = self._external_windows_for(app_id)
        if not found:
            return False

        if was_active is None:
            was_active = self._is_app_active(app_id)

        if len(found) >= 2:
            if not hasattr(self, "_external_cycle_index"):
                self._external_cycle_index = {}

            if was_active:
                curr_idx = self._external_cycle_index.get(app_id, 0)
                next_idx = (curr_idx + 1) % len(found)
            else:
                next_idx = 0

            self._external_cycle_index[app_id] = next_idx
            next_target = found[next_idx]

            try:
                if getattr(next_target, "minimized", False):
                    next_target.restore()
                next_target.activate()
                self._set_app_active(app_id, True)
            except Exception:
                pass
            return True

        target = found[0]
        try:
            if getattr(target, "minimized", False):
                target.restore()
                target.activate()
                self._set_app_active(app_id, True)
            elif was_active is False:
                target.activate()
                self._set_app_active(app_id, True)
            elif was_active is True:
                target.minimize()
                self._set_app_active(app_id, False)
            else:
                clean_id = (app_id or "").strip().lower()
                last_act = getattr(self, "_last_active_app_id", None)
                matches_last = bool(last_act and (clean_id in last_act.lower() or last_act.lower() in clean_id))
                all_ext = [w for w in self._external_windows(fresh=True) if not getattr(w, "minimized", False)]
                is_only_visible = (len(all_ext) <= 1)

                if getattr(target, "focused", False) or matches_last or is_only_visible:
                    target.minimize()
                    self._set_app_active(app_id, False)
                else:
                    target.activate()
                    self._set_app_active(app_id, True)
        except Exception:
            pass
        return True

    def toggle_embedded_app(self, app_id: str, was_active: Optional[bool] = None) -> bool:
        """Toggles minimize / restore / open for dock items."""
        # 1. Windows the compositor owns (external toplevels)
        try:
            if self._toggle_external_window(app_id, was_active=was_active):
                return True
        except Exception:
            pass

        clean_id = (app_id or "").strip().lower()

        # 2. Check if window is already open in in-process window manager
        if hasattr(self, "window_manager") and self.window_manager:
            curr_wins = self.window_manager.get_windows_for_app(clean_id, workspace=self.window_manager.active_workspace)
            if not curr_wins:
                for c in (clean_id.replace("vitre-", ""), clean_id.split()[0]):
                    curr_wins = self.window_manager.get_windows_for_app(c, workspace=self.window_manager.active_workspace)
                    if curr_wins:
                        clean_id = c
                        break
            if curr_wins:
                self.window_manager.toggle_app(
                    app_id=clean_id,
                    title=getattr(curr_wins[0], "title", clean_id),
                    content_factory=lambda: QWidget(),
                    was_active=was_active
                )
                return True

        # 3. If top-level app in compositor and no window exists yet: launch it
        try:
            from src.vitre_shell.services import toplevel_apps
            if toplevel_apps.is_toplevel_app(app_id) or toplevel_apps.is_toplevel_app(clean_id):
                return toplevel_apps.toggle(app_id or clean_id, was_active=was_active)
        except Exception:
            pass

        def _wm_toggle(wm_app_id, title, content_factory, icon_name, initial_size):
            return self.window_manager.toggle_app(
                app_id=wm_app_id,
                title=title,
                content_factory=content_factory,
                icon_name=icon_name,
                initial_size=initial_size,
                was_active=was_active
            )

        if "settings" in clean_id or "preferences" in clean_id:
            from src.vitre_settings.window import create_settings_widget
            _wm_toggle(
                wm_app_id="vitre-settings",
                title=f"{_('Vitre Settings')} - {_('Control Center')}",
                content_factory=lambda: create_settings_widget(start_tab="home"),
                icon_name="settings",
                initial_size=QSize(1240, 720)
            )
            return True
        elif "terminal" in clean_id:
            from src.vitre_terminal.window import create_terminal_widget
            _wm_toggle(
                wm_app_id="vitre-terminal",
                title=_("Terminal"),
                content_factory=lambda: create_terminal_widget(),
                icon_name="terminal",
                initial_size=QSize(860, 540)
            )
            return True
        elif "files" in clean_id or "nautilus" in clean_id or "thunar" in clean_id or "file-manager" in clean_id:
            from src.vitre_files.window import create_files_widget
            _wm_toggle(
                wm_app_id="vitre-files",
                title=_("Files"),
                content_factory=lambda: create_files_widget(),
                icon_name="folder",
                initial_size=QSize(960, 600)
            )
            return True
        elif "store" in clean_id or "software" in clean_id:
            from src.vitre_store import create_store_widget
            _wm_toggle(
                wm_app_id="vitre-store",
                title=_("Vitre Store"),
                content_factory=lambda: create_store_widget(),
                icon_name="store",
                initial_size=QSize(1040, 680)
            )
            return True
        elif "sysman" in clean_id or "taskmgr" in clean_id or "system-monitor" in clean_id:
            from src.vitre_sysman.window import create_sysman_widget
            _wm_toggle(
                wm_app_id="vitre-sysman",
                title=_("System Manager"),
                content_factory=lambda: create_sysman_widget(),
                icon_name="sysman",
                initial_size=QSize(1000, 640)
            )
            return True
        elif "diskman" in clean_id or "disks" in clean_id or "disk-manager" in clean_id:
            from src.vitre_diskman import create_diskman_widget
            _wm_toggle(
                wm_app_id="vitre-diskman",
                title=_("Disk Manager"),
                content_factory=lambda: create_diskman_widget(),
                icon_name="harddrive",
                initial_size=QSize(1220, 700)
            )
            return True
        elif "drivers" in clean_id or "driver" in clean_id:
            from src.vitre_drivers import create_drivers_widget
            _wm_toggle(
                wm_app_id="vitre-drivers",
                title=_("Driver Manager"),
                content_factory=lambda: create_drivers_widget(),
                icon_name="driver",
                initial_size=QSize(1120, 680)
            )
            return True
        elif "photos" in clean_id or "image-viewer" in clean_id:
            from src.vitre_photos.core.content_widget import create_photos_widget
            _wm_toggle(
                wm_app_id="vitre-photos",
                title=_("Photos"),
                content_factory=lambda: create_photos_widget(),
                icon_name="image",
                initial_size=QSize(1120, 720)
            )
            return True
        elif "notepad" in clean_id or "text-editor" in clean_id:
            from src.vitre_notepad.window import create_notepad_widget
            _wm_toggle(
                wm_app_id="vitre-notepad",
                title=_("Notepad"),
                content_factory=lambda: create_notepad_widget(),
                icon_name="notepad",
                initial_size=QSize(960, 640)
            )
            return True
        elif "calculator" in clean_id or "calc" in clean_id:
            from src.vitre_calculator.window import create_calculator_widget
            _wm_toggle(
                wm_app_id="vitre-calculator",
                title=_("Calculator"),
                content_factory=lambda: create_calculator_widget(),
                icon_name="calculator",
                initial_size=QSize(380, 580)
            )
            return True
        elif "clock" in clean_id or "saat" in clean_id or "alarm" in clean_id or "timer" in clean_id or "stopwatch" in clean_id:
            from src.vitre_clock.window import create_clock_widget
            _wm_toggle(
                wm_app_id="vitre-clock",
                title=_("Clock"),
                content_factory=lambda: create_clock_widget(),
                icon_name="clock",
                initial_size=QSize(400, 580)
            )
            return True
        elif "mail" in clean_id or "email" in clean_id:
            from src.vitre_mail import create_mail_widget
            _wm_toggle(
                wm_app_id="vitre-mail",
                title=_("Mail"),
                content_factory=lambda: create_mail_widget(),
                icon_name="mail",
                initial_size=QSize(1140, 720)
            )
            return True
        elif "quickstart" in clean_id or "kilavuz" in clean_id or clean_id in ("help", "vitre-quickstart"):
            from src.vitre_quickstart.window import create_quickstart_widget
            _wm_toggle(
                wm_app_id="vitre-quickstart",
                title=_("Artan System Guide & Help"),
                content_factory=lambda: create_quickstart_widget(),
                icon_name="quickstart",
                initial_size=QSize(1180, 740)
            )
            return True
        elif "videos" in clean_id or "video-player" in clean_id:
            from src.vitre_videos.window import create_videos_widget
            _wm_toggle(
                wm_app_id="vitre-videos",
                title=_("Videos"),
                content_factory=lambda: create_videos_widget(),
                icon_name="video",
                initial_size=QSize(1120, 700)
            )
            return True
        elif "screcorder" in clean_id or "recorder" in clean_id:
            from src.vitre_screcorder.window import VitreRecorderBar

            existing_hud = next((w for w in QApplication.topLevelWidgets() if isinstance(w, VitreRecorderBar)), None)
            if not existing_hud:
                for w in self.findChildren(VitreRecorderBar):
                    existing_hud = w
                    break
            if existing_hud and existing_hud.isVisible():
                existing_hud._close_hud()
            else:
                is_rec = ("--mode record" in clean_id or
                          any(p in ("record", "video") for p in clean_id.split()))
                target_mode = VitreRecorderBar.MODE_RECORD if is_rec else VitreRecorderBar.MODE_SCREENSHOT
                if existing_hud:
                    existing_hud.switch_mode(target_mode)
                    existing_hud.show_hud()
                else:
                    hud = VitreRecorderBar(mode=target_mode, parent=None)
                    hud.show_hud()
            return True
        elif "archive" in clean_id or "file-roller" in clean_id:
            from src.vitre_archive.window import create_archive_widget
            self.window_manager.toggle_app(
                app_id="vitre-archive",
                title=_("Archive Manager"),
                content_factory=lambda: create_archive_widget(),
                icon_name="archive_manager",
                initial_size=QSize(940, 620)
            )
            return True
        elif clean_id in ("vitre-installer", "install-artanos") or "vitre-installer" in clean_id:
            from src.vitre_installer.main import prompt_reboot_to_install_mode
            prompt_reboot_to_install_mode(parent=self)
            return True
        elif "debinstaller" in clean_id or "package-installer" in clean_id or "deb-installer" in clean_id:
            from src.vitre_debinstaller.window import create_debinstaller_widget
            self.window_manager.toggle_app(
                app_id="vitre-debinstaller",
                title=_("Package Installer"),
                content_factory=lambda: create_debinstaller_widget(),
                icon_name="package",
                initial_size=QSize(760, 580)
            )
        # 4. If top-level app in compositor
        try:
            from src.vitre_shell.services import toplevel_apps
            if toplevel_apps.is_toplevel_app(app_id):
                return toplevel_apps.toggle(app_id, was_active=was_active)
        except Exception:
            pass
        return False

    def _external_windows(self, fresh: bool = False) -> list:
        """Top-level application windows, from one compositor query."""
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            return list(external_windows_service.snapshot(max_age=0.0 if fresh else None))
        except Exception:
            return []

    def _update_dock_indicators(self, fresh: bool = False):
        """Updates active running dots (with multi-window count) on Dock and Panel items."""
        if not hasattr(self, "window_manager") or not self.window_manager:
            return
        counts = dict(self.window_manager.get_app_window_counts(current_workspace_only=True) or {})

        # Apps running as their own top-level window are invisible to the
        # in-process window manager: the compositor owns them, so their
        # counts come from one socket query shared by every button. This
        # covers foreign applications too (X11/XWayland clients such as the
        # network manager), not just the shell's own.
        try:
            ext_windows = self._external_windows(fresh=fresh)
            active_ws = getattr(self.window_manager, "active_workspace", 0)
            for w in ext_windows:
                if getattr(w, "workspace", 0) != active_ws and not getattr(w, "minimized", False):
                    continue
                key = (getattr(w, "app_id", "") or getattr(w, "title", "") or "").lower()
                # Button lookups are substring matches, so a one- or two-letter
                # class name would light up every dot on the dock.
                if len(key) < 3:
                    continue
                counts[key] = counts.get(key, 0) + 1
        except Exception:
            pass

        def get_count_for_id(aid: str) -> int:
            if not aid:
                return 0
            aid_clean = aid.replace(".desktop", "").replace("org.gnome.", "").lower()
            c = 0
            for win_app_id, win_count in counts.items():
                w_clean = win_app_id.lower()
                if (aid_clean in w_clean or w_clean in aid_clean or
                    ("files" in aid_clean and "files" in w_clean) or
                    ("nautilus" in aid_clean and "files" in w_clean) or
                    ("settings" in aid_clean and "settings" in w_clean) or
                    ("store" in aid_clean and "store" in w_clean) or
                    ("debinstaller" in aid_clean and "debinstaller" in w_clean) or
                    ("sysman" in aid_clean and "sysman" in w_clean) or
                    ("calculator" in aid_clean and "calculator" in w_clean) or
                    ("calc" in aid_clean and "calc" in w_clean)):
                    c = max(c, win_count)
            return c

        if self.dock and hasattr(self.dock, "app_buttons"):
            for app_id, btn in self.dock.app_buttons.items():
                btn.set_running(get_count_for_id(app_id))

        for p in getattr(self, "panels", []):
            if hasattr(p, "app_buttons") and p.app_buttons:
                for app_id, btn in p.app_buttons.items():
                    btn.set_running(get_count_for_id(app_id))

        # Sabitlenmemiş ama çalışan uygulamalar dock'ta görünsün;
        # kapanıp sabitli olmayanlar kaldırılsın.
        self._sync_dock_running_buttons(counts)

    def _dock_hosts(self):
        hosts = []
        if getattr(self, "dock", None) is not None and hasattr(self.dock, "app_buttons"):
            hosts.append(self.dock)
        for p in getattr(self, "panels", []):
            if hasattr(p, "app_buttons") and p is not getattr(self, "dock", None):
                hosts.append(p)
        return hosts

    def _find_app_dict_for_window(self, win_app_id: str) -> dict:
        """Desktop entry behind a window, so its dock button looks like the
        rest of the dock.

        A compositor window is identified by its xdg app id (or, for X11, its
        WM_CLASS), which is the desktop file's base name for anything that has
        one. Applications with no installed entry still get a button, using the
        window's own title.
        """
        from src.vitre_shell.services.apps_manager import apps_manager
        wl = (win_app_id or "").strip().lower()
        if wl:
            for a in apps_manager.apps:
                for cand in (a.get("id", ""), (a.get("exec", "") or "").split()[0] if a.get("exec") else ""):
                    c = (cand or "").replace(".desktop", "").lower()
                    if c and (c in wl or wl in c):
                        return a
            # A window whose app id is only a class name still has a display
            # name in the catalogue ("Network Connections").
            for a in apps_manager.apps:
                aname = (a.get("name") or "").strip().lower()
                if aname and (aname == wl or wl in aname or aname in wl):
                    return a
        icon = "app"
        try:
            for c in getattr(self.window_manager, "containers", []):
                cid = (getattr(c, "app_id", "") or "").lower()
                if cid and (cid in wl or wl in cid):
                    icon = getattr(c, "icon_name", "app") or "app"
                    break
        except Exception:
            pass
        label = (win_app_id or "").strip() or _("Application")
        return {"id": win_app_id, "name": label, "icon": icon, "exec": win_app_id}

    def _sync_dock_running_buttons(self, counts: dict):
        """Ensures running (even unpinned) apps have dock buttons; prunes idle transient ones."""
        try:
            hosts = self._dock_hosts()
        except Exception:
            return
        if not hosts:
            return
        # Track if any host changes sizeHint to trigger desktop relayout
        before_sizes = {}
        for host in hosts:
            try:
                before_sizes[id(host)] = host.sizeHint().width()
            except Exception:
                pass
        for win_app_id, win_count in (counts or {}).items():
            if not win_app_id or int(win_count or 0) <= 0:
                continue
            try:
                app_dict = self._find_app_dict_for_window(win_app_id)
            except Exception:
                continue
            for host in hosts:
                try:
                    if hasattr(host, "ensure_running_button"):
                        btn = host.ensure_running_button(app_dict)
                        if btn is not None:
                            btn.set_running(max(int(win_count), 1))
                except Exception:
                    continue
        for host in hosts:
            try:
                if hasattr(host, "prune_idle_transient_buttons"):
                    host.prune_idle_transient_buttons()
            except Exception:
                continue
        # If any dock/panel grew/shrank, recompute floating geometry (fit mode needs new width)
        try:
            changed = False
            for host in hosts:
                try:
                    if host.sizeHint().width() != before_sizes.get(id(host), 0):
                        changed = True
                        break
                except Exception:
                    pass
            if changed and hasattr(self, "_layout_floating_widgets"):
                # Schedule on next event loop to avoid re-entrancy during window_manager signals
                QTimer.singleShot(0, self._layout_floating_widgets)
        except Exception:
            pass

    def _update_dock_active_app(self, app_id):
        """Highlights the active app in the dock and panels."""
        for host in self._dock_hosts():
            if hasattr(host, "update_active_app"):
                try:
                    host.update_active_app(app_id)
                except Exception:
                    pass

    def _create_desktop_folder(self, target_pos: Optional[QPoint] = None):
        from src.vitre_files.core import FileOperations
        desktop_dir = self.shortcuts.desktop_dir if (hasattr(self, "shortcuts") and self.shortcuts) else (Path.home() / "Desktop")
        pos = target_pos or getattr(getattr(self, "shortcuts", None), "_last_context_pos", None) or getattr(self, "_last_context_pos", None)
        if not pos:
            try:
                gcursor = QCursor.pos()
                pos = self.shortcuts.mapFromGlobal(gcursor) if hasattr(self, "shortcuts") and self.shortcuts else self.mapFromGlobal(gcursor)
            except Exception:
                pos = None
        if hasattr(self, "shortcuts") and self.shortcuts and pos:
            self.shortcuts.set_next_created_item_position(pos)

        target = FileOperations.create_folder(desktop_dir)
        if target:
            if hasattr(self, "shortcuts") and self.shortcuts:
                if pos:
                    self.shortcuts.set_pending_position(target, pos)
                self.shortcuts.load_desktop_items()
                self.shortcuts.select_and_edit_item(target)

    def _create_desktop_doc(self, target_pos: Optional[QPoint] = None):
        from src.vitre_files.core import FileOperations
        desktop_dir = self.shortcuts.desktop_dir if (hasattr(self, "shortcuts") and self.shortcuts) else (Path.home() / "Desktop")
        pos = target_pos or getattr(getattr(self, "shortcuts", None), "_last_context_pos", None) or getattr(self, "_last_context_pos", None)
        if not pos:
            try:
                gcursor = QCursor.pos()
                pos = self.shortcuts.mapFromGlobal(gcursor) if hasattr(self, "shortcuts") and self.shortcuts else self.mapFromGlobal(gcursor)
            except Exception:
                pos = None
        if hasattr(self, "shortcuts") and self.shortcuts and pos:
            self.shortcuts.set_next_created_item_position(pos)

        target = FileOperations.create_file(desktop_dir, name=_("New Document.txt"))
        if target:
            if hasattr(self, "shortcuts") and self.shortcuts:
                if pos:
                    self.shortcuts.set_pending_position(target, pos)
                self.shortcuts.load_desktop_items()
                self.shortcuts.select_and_edit_item(target)

    def on_snapshot(self, state: dict):
        # Faz 1: ilgili bölüm değişmediyse update_state çağrısını atla.
        # (Her yavaş poll + her bus olayında çağrılır; widget'lar zaten
        # kendi içinde de korunur — bu, çağrı ve sinyal maliyetini keser.)
        try:
            panel_sig = repr((
                state.get("audio"), state.get("network"), state.get("battery"),
                state.get("bluetooth"), state.get("notifications"),
            ))
            if panel_sig != getattr(self, "_last_panel_sig", None):
                self._last_panel_sig = panel_sig
                for p in self.panels:
                    p.update_state(state)
            qs_sig = repr((
                state.get("network"), state.get("bluetooth"), state.get("audio"),
                state.get("brightness"), state.get("mirror"),
                state.get("battery"), state.get("config"),
            ))
            if qs_sig != getattr(self, "_last_qs_sig", None):
                self._last_qs_sig = qs_sig
                self.quick_settings.update_state(state)
        except Exception:
            for p in self.panels:
                p.update_state(state)
            self.quick_settings.update_state(state)
        wp = state.get("wallpaper", {}).get("current", "")
        if wp and wp != getattr(self.wallpaper, "_path", ""):
            self._apply_wallpaper(wp)

    def showEvent(self, event):
        super().showEvent(event)
        if sys.platform == "win32":
            self.lower()
        self.wallpaper.setGeometry(0, 0, self.width(), self.height())
        self.wallpaper.lower()
        self.wallpaper._rescale()
        self.shortcuts.setGeometry(0, 0, self.width(), self.height())
        self.shortcuts.lower()
        self.wallpaper.lower()
        if hasattr(self, "blur_overlay"):
            self.blur_overlay.setGeometry(self.rect())
        if hasattr(self, "lock_screen_overlay") and self.lock_screen_overlay:
            self.lock_screen_overlay.setGeometry(self.rect())
        if hasattr(self, "window_switcher") and self.window_switcher:
            self.window_switcher.setGeometry(self.rect())
        self._schedule_blurred_backdrop_update(120)
        self._layout_floating_widgets()
        self._update_background_blur()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.wallpaper.setGeometry(0, 0, self.width(), self.height())
        self.wallpaper.lower()
        self.shortcuts.setGeometry(0, 0, self.width(), self.height())
        self.shortcuts.lower()
        self.wallpaper.lower()
        self.launcher.setGeometry(self.rect())
        if hasattr(self, "blur_overlay"):
            self.blur_overlay.setGeometry(self.rect())
            self.blur_overlay.update()
        if hasattr(self, "lock_screen_overlay") and self.lock_screen_overlay:
            self.lock_screen_overlay.setGeometry(self.rect())
        if hasattr(self, "window_switcher") and self.window_switcher:
            self.window_switcher.setGeometry(self.rect())
        if hasattr(self, "night_light_overlay") and self.night_light_overlay:
            self.night_light_overlay.sync_geometry()
            if self.night_light_overlay.isVisible():
                self.night_light_overlay.raise_()
        # Faz 0: sürükleme sırasında her karede blur üretme, debounce'la.
        self._schedule_blurred_backdrop_update(120)
        self._layout_floating_widgets()

    def lock_screen(self):
        """Displays the fullscreen frosted acrylic lock screen."""
        self._hide_flyouts()
        if hasattr(self, "lock_screen_overlay") and self.lock_screen_overlay:
            self.push_shell_overlay("lock_screen", OVERLAY_MENU)
            self.lock_screen_overlay.setGeometry(self.rect())
            self.lock_screen_overlay.show_lock()
            self.lock_screen_overlay.raise_()

    def _on_bus_lock_screen(self, data: dict):
        if data.get("locked", False):
            self.lock_screen()
        else:
            if hasattr(self, "lock_screen_overlay") and self.lock_screen_overlay:
                self.lock_screen_overlay.hide_lock()
            self.release_shell_overlay("lock_screen")

    def _on_bus_wallpaper_changed(self, data: dict):
        new_path = data.get("path", "") if isinstance(data, dict) else ""
        if new_path:
            self._apply_wallpaper(new_path)

    def _start_notification_backends(self):
        """Starts the shell-owned notification socket and D-Bus daemon."""
        try:
            from src.vitre_shell.services.notifications import notification_service
            notification_service.start_ipc_server()
        except Exception as exc:
            logger.debug("Notification IPC start failed: %s", exc)

        try:
            from src.vitre_shell.services.notifications import notification_service
            from src.vitre_shell.services.notification_dbus import NotificationDBusService
            self.notification_dbus = NotificationDBusService(notification_service, parent=self)
            if not self.notification_dbus.start():
                self.notification_dbus = None
        except Exception as exc:
            self.notification_dbus = None
            logger.debug("Notification D-Bus start failed: %s", exc)

        try:
            from src.vitre_shell.services.event_notifications import event_notifications
            event_notifications.start()
        except Exception:
            pass

    def _on_mail_notification_open(self, data=None):
        """Opens Vitre Mail, deep-linking to the clicked message when known."""
        mail_id = ""
        if isinstance(data, dict):
            mail_id = str(data.get("mail_id") or "")
        target = f'vitre-mail --open-mail "{mail_id}"' if mail_id else "vitre-mail"
        if getattr(self, "bridge", None):
            self.bridge.launch_app(target)

    def _apply_wallpaper(self, path: str):
        """Shows a wallpaper and republishes everything derived from it.

        Shared by the in-process bus event and the config file poll: since
        Settings runs as its own process, a wallpaper picked there arrives
        here only as a change to `wallpaper.current`.
        """
        # Invalidate blur cache so _update_blurred_backdrop always regenerates
        self._blur_last_path = ""
        self._blur_last_intensity = None
        self.wallpaper.set_wallpaper(path)
        self.wallpaper.update()
        try:
            from src.vitre_shell.services.swaybg_service import sync_swaybg_wallpaper
            sync_swaybg_wallpaper(path)
        except Exception:
            pass
        try:
            self._update_blurred_backdrop()
        except Exception:
            pass
        self._force_repaint_all()

    def _poll_external_wallpaper(self):
        """Picks up wallpaper changes made by another process."""
        try:
            config.check_for_external_changes()
        except Exception:
            pass
        try:
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            if wallpaper_service.reload_from_config():
                self._apply_wallpaper(wallpaper_service.current_wallpaper)
        except Exception:
            pass

    def _on_blur_intensity_changed(self, intensity=None):
        self._blur_last_intensity = None
        self._update_blurred_backdrop()
        self._force_repaint_all()

    def _on_blur_enabled_changed(self, enabled=None):
        self._blur_last_intensity = None
        self._update_blurred_backdrop()
        self._force_repaint_all()

    def _poll_config_changes(self):
        try:
            config.check_for_external_changes()
        except Exception:
            pass

    def _on_bus_theme_changed(self, mode: Any):
        if getattr(self, "_theme_switching", False):
            return
        mode_str = getattr(mode, "mode", mode)
        mode_val = str(getattr(mode_str, "value", mode_str)).lower()
        if mode_val != self.theme.mode:
            self._on_theme_updated(mode_val)

    def _on_lock_screen_unlocked(self, username: str):
        logger.info(f"Lock screen unlocked for {username}")
        self.release_shell_overlay("lock_screen")
        self.activateWindow()
        if hasattr(self, "wallpaper") and self.wallpaper:
            self.wallpaper.update()
        self.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        self.lower()
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.WindowDeactivate):
            if not (QGuiApplication.mouseButtons() & Qt.LeftButton):
                self._marquee_active = False
                if hasattr(self, "rubber_band") and self.rubber_band and self.rubber_band.isVisible():
                    self.rubber_band.hide()
                if hasattr(self, "shortcuts") and self.shortcuts and hasattr(self.shortcuts, "_end_rubber_band"):
                    self.shortcuts._end_rubber_band()
            try:
                popup = getattr(self, "_dock_preview_popup", None)
                if popup and popup.isVisible():
                    popup.hide()
            except Exception:
                pass
            for host in (getattr(self, "dock", None), getattr(self, "bottom_panel", None)):
                if host and hasattr(host, "app_buttons") and host.app_buttons:
                    for btn in list(host.app_buttons.values()):
                        try:
                            btn.setDown(False)
                            btn._preview_visible = False
                            if hasattr(btn, "_show_timer"):
                                btn._show_timer.stop()
                            btn.update()
                        except Exception:
                            pass

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.lower()

    def nativeEvent(self, event_type, message):
        """Prevents desktop window from stealing global top-level focus/activation when clicked."""
        if sys.platform == "win32" and event_type == b"windows_generic_MSG":
            try:
                import ctypes
                from ctypes import wintypes
                class MSG(ctypes.Structure):
                    _fields_ = [
                        ("hwnd", wintypes.HWND),
                        ("message", wintypes.UINT),
                        ("wParam", wintypes.WPARAM),
                        ("lParam", wintypes.LPARAM),
                        ("time", wintypes.DWORD),
                        ("pt", wintypes.POINT),
                    ]
                msg = MSG.from_address(int(message))
                # WM_MOUSEACTIVATE = 0x0021 -> MA_NOACTIVATE = 3
                if msg.message == 0x0021:
                    return True, 3
            except Exception:
                pass
        return super().nativeEvent(event_type, message)

    def mousePressEvent(self, event):
        self.lower()
        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self._marquee_active = False
            super().mousePressEvent(event)
            return

        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        # 1. Guard against clicks over Panels
        for p in getattr(self, "panels", []):
            if p and p.isVisible() and p.geometry().contains(pos):
                self._marquee_active = False
                event.accept()
                return

        # 2. Guard against clicks over Dock
        if getattr(self, "dock", None) and self.dock.isVisible() and self.dock.geometry().contains(pos):
            self._marquee_active = False
            event.accept()
            return

        # 3. Guard against clicks over Flyouts
        for f in (getattr(self, "tray_flyout", None), getattr(self, "quick_settings", None),
                  getattr(self, "calendar", None), getattr(self, "notif_center", None)):
            if f and f.isVisible() and f.geometry().contains(pos):
                self._marquee_active = False
                event.accept()
                return

        # 4. Guard against clicks over Window Containers (Activate window instead)
        if hasattr(self, "window_manager") and self.window_manager:
            for win in self.window_manager.windows.values():
                if win.isVisible() and win.geometry().contains(pos):
                    self._marquee_active = False
                    win.activate()
                    event.accept()
                    return

        # 5. Empty Desktop click: hide flyouts, close launcher, clear preview popup and window focus
        self._hide_flyouts_and_launcher()
        try:
            popup = getattr(self, "_dock_preview_popup", None)
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        for host in self._dock_hosts():
            if host and hasattr(host, "app_buttons") and host.app_buttons:
                for btn in list(host.app_buttons.values()):
                    try:
                        btn.setDown(False)
                        btn._preview_visible = False
                        btn._hovered = False
                        if hasattr(btn, "_is_active_at_press"):
                            btn._is_active_at_press = None
                        if hasattr(btn, "_show_timer"):
                            btn._show_timer.stop()
                        btn.update()
                    except Exception:
                        pass
        self._last_active_app_id = None
        if hasattr(self, "window_manager") and self.window_manager:
            self.window_manager.clear_active_focus()
        self._update_dock_active_app(None)

        if event.button() == Qt.LeftButton:
            # Check if click is over a shortcut button
            over_button = False
            try:
                shortcuts_layer = getattr(self, "shortcuts", None)
                if shortcuts_layer and hasattr(shortcuts_layer, "buttons"):
                    for btn in shortcuts_layer.buttons:
                        if btn and btn.isVisible():
                            btn_rect = QRect(shortcuts_layer.mapTo(self, btn.pos()), btn.size())
                            if btn_rect.contains(pos):
                                over_button = True
                                break
            except Exception:
                over_button = False

            self.press_over_button = over_button
            if not over_button:
                self._marquee_active = True
                is_ctrl = bool(event.modifiers() & Qt.ControlModifier)
                try:
                    if not is_ctrl:
                        self.shortcuts.clear_selection()
                        self._marquee_initial_selected = set()
                    else:
                        self._marquee_initial_selected = set(self.shortcuts.selected_buttons())
                except Exception:
                    pass

                try:
                    self.rubber_band_origin = pos
                    self.rubber_band.setGeometry(QRect(self.rubber_band_origin, QSize()))
                except Exception:
                    pass
                event.accept()
            else:
                self._marquee_active = False
                event.ignore()
        else:
            self._marquee_active = False
            super().mousePressEvent(event)

    def start_app_drag(self, app_info: dict, global_pos: QPoint):
        """Initiates a smooth interactive floating shortcut drag session from the launcher onto the desktop."""
        if hasattr(self, "launcher") and self.launcher:
            try:
                self.launcher.close_immediate()
            except Exception:
                self.launcher.hide()

        self._dragging_app = app_info
        try:
            from src.vitre_shell.components.common import create_app_drag_pixmap
            pix, _ = create_app_drag_pixmap(app_info, self.theme)
        except Exception:
            pix = None

        if pix is not None and not pix.isNull():
            from src.vitre_ui import VitreLabel
            preview = VitreLabel(parent=self)
            preview.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            preview.setPixmap(pix)
            preview.setFixedSize(pix.size())
            local_pos = self.mapFromGlobal(global_pos)
            preview.move(local_pos.x() - 44, local_pos.y() - 41)
            preview.show()
            preview.raise_()
            self._drag_preview = preview
        else:
            self._drag_preview = None

        try:
            QApplication.setOverrideCursor(Qt.ClosedHandCursor)
        except Exception:
            pass
        try:
            self.grabMouse()
        except Exception:
            pass

    def _cancel_app_drag(self):
        self._dragging_app = None
        if hasattr(self, "_drag_preview") and self._drag_preview:
            try:
                self._drag_preview.hide()
                self._drag_preview.deleteLater()
            except Exception:
                pass
            self._drag_preview = None
        try:
            self.releaseMouse()
        except Exception:
            pass
        try:
            QApplication.restoreOverrideCursor()
        except Exception:
            pass

    def mouseMoveEvent(self, event):
        if getattr(self, "_dragging_app", None):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if hasattr(self, "_drag_preview") and self._drag_preview:
                self._drag_preview.move(pos.x() - 44, pos.y() - 41)
                self._drag_preview.raise_()
            event.accept()
            return

        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self._marquee_active = False
            super().mouseMoveEvent(event)
            return

        if not getattr(self, "_marquee_active", False) or self.press_over_button:
            event.ignore()
            return
        if event.buttons() & Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            rect = QRect(self.rubber_band_origin, pos).normalized()
            self.rubber_band.setGeometry(rect)
            if not self.rubber_band.isVisible():
                if (pos - self.rubber_band_origin).manhattanLength() >= QApplication.startDragDistance():
                    self.rubber_band.show()

            if self.rubber_band.isVisible():
                is_ctrl = bool(event.modifiers() & Qt.ControlModifier)
                for btn in self.shortcuts.buttons:
                    btn_rect = QRect(self.shortcuts.mapTo(self, btn.pos()), btn.size())
                    in_rect = rect.intersects(btn_rect)
                    if is_ctrl:
                        if in_rect:
                            if btn in self._marquee_initial_selected:
                                self.shortcuts.deselect_button(btn)
                            else:
                                self.shortcuts.select_button(btn)
                        else:
                            if btn in self._marquee_initial_selected:
                                self.shortcuts.select_button(btn)
                            else:
                                self.shortcuts.deselect_button(btn)
                    else:
                        if in_rect:
                            self.shortcuts.select_button(btn)
                        else:
                            self.shortcuts.deselect_button(btn)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if getattr(self, "_dragging_app", None):
            app = self._dragging_app
            self._cancel_app_drag()
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if not self._is_pos_over_window_or_panel(pos):
                if hasattr(self, "shortcuts") and self.shortcuts:
                    gpos = self.mapToGlobal(pos)
                    layer_pos = self.shortcuts.mapFromGlobal(gpos)
                    self.shortcuts.add_shortcut_at(app, layer_pos)
            event.accept()
            return

        if hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self._marquee_active = False
            super().mouseReleaseEvent(event)
            return

        self._marquee_active = False
        if event.button() == Qt.LeftButton:
            if self.rubber_band.isVisible():
                self.rubber_band.hide()
                self.press_over_button = False
                self._marquee_initial_selected = set()
                event.accept()
                return
            self.press_over_button = False
            self._marquee_initial_selected = set()
        super().mouseReleaseEvent(event)

    def _is_pos_over_window_or_panel(self, pos: QPoint) -> bool:
        """Returns True if the position is within any visible subwindow, top panel, dock, or bottom panel."""
        if hasattr(self, "window_manager") and self.window_manager:
            containers = getattr(self.window_manager, "containers", [])
            if not containers and hasattr(self.window_manager, "windows"):
                containers = list(self.window_manager.windows.values())
            for win in containers:
                if win.isVisible() and getattr(win, "window_state", None) != WindowState.MINIMIZED and win.geometry().contains(pos):
                    return True
        if hasattr(self, "dock") and self.dock and self.dock.isVisible() and self.dock.geometry().contains(pos):
            return True
        if hasattr(self, "top_panel") and self.top_panel and self.top_panel.isVisible() and self.top_panel.geometry().contains(pos):
            return True
        if hasattr(self, "bottom_panel") and self.bottom_panel and self.bottom_panel.isVisible() and self.bottom_panel.geometry().contains(pos):
            return True
        return False

    def contextMenuEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

        # Check if the right-click occurred over any visible window container or panel
        if self._is_pos_over_window_or_panel(pos):
            event.accept()
            return

        target_pos = None
        if hasattr(self, "shortcuts") and self.shortcuts:
            target_pos = self.shortcuts.mapFromGlobal(gpos)
        else:
            target_pos = pos
        self.show_desktop_context_menu(gpos, target_pos=target_pos)

    def dragEnterEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut-item") or mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut-item") or mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut-item"):
            try:
                raw_ids = json.loads(mime.data("application/x-vitre-shortcut-item").data().decode("utf-8"))
            except Exception:
                raw_ids = []
            if raw_ids and hasattr(self, "shortcuts") and self.shortcuts:
                moved_buttons = [b for b in self.shortcuts.buttons if self.shortcuts._get_shortcut_id(b) in raw_ids]
                if moved_buttons:
                    base_btn = moved_buttons[0]
                    gpos = self.mapToGlobal(pos)
                    layer_pos = self.shortcuts.mapFromGlobal(gpos)
                    base_offset = layer_pos - QPoint(base_btn.width() // 2, base_btn.height() // 2)
                    orig_base_pos = base_btn.pos()
                    for btn in moved_buttons:
                        delta = btn.pos() - orig_base_pos
                        new_x = max(8, min(self.shortcuts.width() - btn.width() - 8, base_offset.x() + delta.x()))
                        new_y = max(8, min(self.shortcuts.height() - btn.height() - 8, base_offset.y() + delta.y()))
                        btn.move(new_x, new_y)
                    self.shortcuts.snap_buttons_to_grid(moved_buttons)
                    self.shortcuts.save_shortcut_positions()
                    event.acceptProposedAction()
                    return

        if mime.hasFormat("application/x-vitre-shortcut"):
            raw = mime.data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            if app_info:
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                gpos = self.mapToGlobal(pos)
                layer_pos = self.shortcuts.mapFromGlobal(gpos)
                self.shortcuts.add_shortcut_at(app_info, layer_pos)
                event.acceptProposedAction()
                return

        sources = _extract_drag_paths(mime)
        if sources:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            gpos = self.mapToGlobal(pos)
            layer_pos = self.shortcuts.mapFromGlobal(gpos)
            desktop_res = self.shortcuts.desktop_dir.resolve()
            all_internal = all(s.resolve().parent == desktop_res for s in sources)

            if all_internal:
                source_set = {s.resolve() for s in sources}
                moved_buttons = [b for b in self.shortcuts.buttons if b.file_path and b.file_path.resolve() in source_set]
                if moved_buttons:
                    base_btn = moved_buttons[0]
                    base_offset = layer_pos - QPoint(44, 41)
                    orig_base_pos = base_btn.pos()
                    for btn in moved_buttons:
                        delta = btn.pos() - orig_base_pos
                        new_x = max(8, min(self.shortcuts.width() - btn.width() - 8, base_offset.x() + delta.x()))
                        new_y = max(8, min(self.shortcuts.height() - btn.height() - 8, base_offset.y() + delta.y()))
                        btn.move(new_x, new_y)
                    self.shortcuts.snap_buttons_to_grid(moved_buttons)
                    if hasattr(self.shortcuts, "save_shortcut_positions"):
                        self.shortcuts.save_shortcut_positions()
                event.acceptProposedAction()
                return
            else:
                valid_sources = [
                    s for s in sources
                    if s.resolve() != desktop_res
                    and not desktop_res.is_relative_to(s.resolve())
                    and s.resolve().parent != desktop_res
                ]
                if valid_sources:
                    if hasattr(self, "shortcuts") and self.shortcuts:
                        for s in valid_sources:
                            target = (self.shortcuts.desktop_dir / s.name).resolve()
                            if hasattr(self.shortcuts, "set_pending_position"):
                                self.shortcuts.set_pending_position(target, layer_pos)
                            else:
                                if not hasattr(self.shortcuts, "_pending_drop_positions"):
                                    self.shortcuts._pending_drop_positions = {}
                                self.shortcuts._pending_drop_positions[target] = layer_pos
                    from src.vitre_files.core import FileOperations
                    ok = FileOperations.move_items(valid_sources, self.shortcuts.desktop_dir, is_async=True)
                    if ok:
                        self.shortcuts.load_desktop_items()
                    event.acceptProposedAction()
                    return

        super().dropEvent(event)

    def _layout_floating_widgets(self):
        is_fs_open = self._shell_chrome_hidden()
        top_floating = bool(self.theme.config.get("panel.topFloating", True))
        dock_floating = bool(self.theme.config.get("panel.dockFloating", True))
        dock_width = self.theme.config.get("panel.dockWidth", "full")
        panel_pos = self.theme.config.get("panel.panelPos", "center")

        # 1. Floating Top Navigation Panel
        if self.top_panel:
            top_m = 6 if top_floating else 0
            side_m = 8 if top_floating else 0
            panel_w = self.width() - (2 * side_m)
            panel_h = self.theme.panel_height
            self.top_panel.setGeometry(side_m, top_m, panel_w, panel_h)
            if not is_fs_open:
                self.top_panel.show()
                self.top_panel.raise_()
            else:
                self.top_panel.hide()

        # 2. Notification stack: top-right, strictly below the top panel
        if hasattr(self, "notif_stack") and self.notif_stack:
            if hasattr(self.notif_stack, "_update_geometry"):
                self.notif_stack._update_geometry()
            else:
                top_offset = (self.top_panel.geometry().bottom() + 10) if (self.top_panel and not is_fs_open) else 12
                w = 340
                self.notif_stack.setGeometry(self.width() - w - 16, top_offset, w, 200)
            qs = getattr(self, "quick_settings", None)
            if qs and qs.isVisible() and not getattr(getattr(qs, "animator", None), "is_closing", False):
                self.notif_stack.stackUnder(qs)
                qs.raise_()
            else:
                self.notif_stack.raise_()

        # 3. Dock (Dual Mode)
        if self.dock:
            dock_h = self.theme.dock_height
            bot_m = 10 if dock_floating else 0
            side_m = 8 if dock_floating else 0

            if dock_width == "full":
                dock_w = self.width() - (2 * side_m)
                dock_x = side_m
            else:
                dock_w = self.dock.sizeHint().width()
                if panel_pos == "left":
                    dock_x = side_m + 8
                elif panel_pos == "right":
                    dock_x = self.width() - dock_w - side_m - 8
                else:
                    dock_x = (self.width() - dock_w) // 2

            dock_y = self.height() - dock_h - bot_m
            self.dock.setGeometry(dock_x, dock_y, dock_w, dock_h)
            dock_enabled = self.theme.config.get("dock.enabled", True)
            if not is_fs_open and dock_enabled:
                self.dock.show()
                self.dock.raise_()
                popup = getattr(self, "_dock_preview_popup", None)
                if popup and popup.isVisible():
                    popup.raise_()
            else:
                self.dock.hide()

        # 4. Single Bottom Panel (if bottom mode active)
        if self.bottom_panel:
            panel_h = self.theme.dock_height
            bot_m = 6 if dock_floating else 0
            side_m = 8 if dock_floating else 0

            if dock_width == "fit":
                # Dynamic panel expansion: compute preferred width based on content
                max_fit_limit = int(self.theme.config.get("panel.maxFitWidth", 1360)) if hasattr(self.theme, "config") else 1360
                max_allowed = min(self.width() - (2 * side_m), max_fit_limit)
                if hasattr(self.bottom_panel, "preferred_fit_width"):
                    pref_w = self.bottom_panel.preferred_fit_width()
                    panel_w = max(300, min(pref_w, max_allowed))
                else:
                    panel_w = min(self.width() - (2 * side_m), 760)

                if panel_pos == "left":
                    panel_x = side_m + 8
                elif panel_pos == "right":
                    panel_x = self.width() - panel_w - side_m - 8
                else:
                    panel_x = (self.width() - panel_w) // 2
            else:
                panel_w = self.width() - (2 * side_m)
                panel_x = side_m

            self.bottom_panel.setGeometry(panel_x, self.height() - panel_h - bot_m, panel_w, panel_h)
            if not is_fs_open:
                self.bottom_panel.show()
                self.bottom_panel.raise_()
            else:
                self.bottom_panel.hide()

        # 5. OSD: center-bottom, above the dock / bottom panel. While the
        # chrome is hidden (fullscreen launcher or a fullscreen app) there is
        # no dock to sit above, so the OSD drops to the bottom edge.
        dock_h = self.theme.dock_height if (self.dock or self.bottom_panel) else 0
        if is_fs_open:
            dock_h = 0
        self.osd.move(
            (self.width() - self.osd.width()) // 2,
            self.height() - self.osd.height() - dock_h - 24,
        )

        # 6. Update inner alignment for panels and dock
        for p in getattr(self, "panels", []):
            if p and hasattr(p, "update_alignment"):
                p.update_alignment()
        if getattr(self, "dock", None) and hasattr(self.dock, "update_alignment"):
            self.dock.update_alignment()

        # 7. Resync notification center geometry if currently open
        if hasattr(self, "notif_center") and self.notif_center.isVisible():
            self._sync_notif_center_geometry()

        # 8. Resync quick settings geometry if currently open
        if hasattr(self, "quick_settings") and self.quick_settings.isVisible():
            self._sync_quick_settings_geometry()

        # 9. Tell desktop shortcuts layer to reserve space for bottom panel/dock and top panel
        if self.shortcuts:
            bottom_reserve = 64
            if self.bottom_panel:
                panel_h = self.theme.dock_height
                bot_m = 6 if dock_floating else 0
                bottom_reserve = panel_h + bot_m + 8
            elif self.dock:
                dock_h = self.theme.dock_height
                bot_m = 10 if dock_floating else 0
                bottom_reserve = dock_h + bot_m + 8
            self.shortcuts.set_bottom_reserve(bottom_reserve)

            top_reserve = 16
            if self.top_panel and self.top_panel.isVisible():
                top_m = 6 if top_floating else 0
                top_reserve = self.theme.panel_height + top_m + 10
            self.shortcuts.set_top_reserve(top_reserve)

        # 10. Stable chrome reserves for the maximized-window work area.
        # While a fullscreen app owns the output the panels are hidden, and
        # WindowManager.get_safe_work_area() would otherwise fall back to zero
        # and let maximized windows grow underneath the hidden chrome.
        # get_safe_work_area() reads the panel's inclusive bottom edge when it
        # is visible; mirror that exact number so hiding the panel cannot
        # change the work area by a pixel.
        self.top_panel_height = (
            self.top_panel.geometry().bottom() if self.top_panel else 0
        )
        if self.bottom_panel:
            bot_m = 6 if dock_floating else 0
            self.bottom_inset = self.theme.dock_height + bot_m + 6
        elif self.dock:
            bot_m = 10 if dock_floating else 0
            self.bottom_inset = self.theme.dock_height + bot_m + 6
        else:
            self.bottom_inset = 0

        if is_fs_open and hasattr(self, "launcher") and self.launcher and self.launcher.isVisible():
            self.launcher.raise_()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and getattr(self, "_dragging_app", None):
            self._cancel_app_drag()
            event.accept()
            return

        if event.key() == Qt.Key.Key_F5:
            self._refresh_desktop()
            event.accept()
            return

        # Do not process desktop shortcut keys when an embedded subwindow is active
        try:
            wm = getattr(self, "window_manager", None)
            if wm is not None and getattr(wm, "active_window", None) is not None:
                super().keyPressEvent(event)
                return
        except Exception:
            pass

        if hasattr(self, "shortcuts") and self.shortcuts:
            # Check if any shortcut button is currently in inline rename mode
            if any(getattr(b, "_is_renaming", False) for b in getattr(self.shortcuts, "buttons", [])):
                super().keyPressEvent(event)
                return

            if event.modifiers() & Qt.ControlModifier:
                if event.key() == Qt.Key_C:
                    self.shortcuts._action_copy()
                    event.accept()
                    return
                elif event.key() == Qt.Key_X:
                    self.shortcuts._action_cut()
                    event.accept()
                    return
                elif event.key() == Qt.Key_V:
                    self.shortcuts._action_paste()
                    event.accept()
                    return
                elif event.key() == Qt.Key_A:
                    for btn in getattr(self.shortcuts, "buttons", []):
                        self.shortcuts.select_button(btn)
                    event.accept()
                    return
            elif event.key() == Qt.Key_Escape:
                self.shortcuts._action_cancel_cut()
                self.shortcuts.clear_selection()
                event.accept()
                return
            elif event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Back):
                sel = self.shortcuts.selected_buttons()
                if sel:
                    self.shortcuts._handle_delete_key()
                    event.accept()
                    return

        super().keyPressEvent(event)

    def _on_window_layer_changed(self):
        """Called when windows open or change; ensures night light overlay remains on top."""
        self._update_dock_indicators()
        if self.is_fullscreen_launcher_active():
            if hasattr(self, "launcher") and self.launcher:
                self.launcher.raise_()
        if hasattr(self, "night_light_overlay") and self.night_light_overlay and self.night_light_overlay.isVisible():
            self.night_light_overlay.raise_()

    def _on_window_active_changed(self, aid: Optional[str]):
        """Called when active window changes."""
        # An embedded window losing focus is not the end of the story: focus
        # may have moved to a top-level app, which the window manager cannot
        # see, so the compositor decides who is highlighted.
        self._update_dock_indicators(fresh=True)
        self._update_dock_active_app(aid or self._current_active_app_id())
        if self.is_fullscreen_launcher_active():
            if hasattr(self, "launcher") and self.launcher:
                self.launcher.raise_()
        if hasattr(self, "night_light_overlay") and self.night_light_overlay and self.night_light_overlay.isVisible():
            self.night_light_overlay.raise_()

    def _raise_night_light_if_active(self):
        """Ensures night light and HDR filter overlay strictly sits on top of all panels and menus."""
        if hasattr(self, "night_light_overlay") and self.night_light_overlay and self.night_light_overlay.isVisible():
            self.night_light_overlay.raise_()

    def _apply_night_light_from_ipc(self, enabled: bool, temperature: int):
        """Applies a Night Light state sent by another Vitre app (e.g. Settings)."""
        from src.vitre_shell.services.brightness import brightness_service
        brightness_service.apply_night_light(enabled, temperature, persist=False)

    def _on_night_light_changed(self, data: dict):
        """Live reaction to night light toggle or temperature slider change."""
        if not isinstance(data, dict):
            return
        enabled = bool(data.get("enabled", False))
        temp = int(data.get("temperature", 4500))
        if hasattr(self, "night_light_overlay") and self.night_light_overlay:
            self.night_light_overlay.set_night_light(enabled, temp)
            self.night_light_overlay.sync_geometry()
            from src.vitre_shell.services.brightness import brightness_service
            if enabled or brightness_service.hdr_enabled:
                self.night_light_overlay.show()
                self._raise_night_light_if_active()
            else:
                self.night_light_overlay.hide()
            self.night_light_overlay.update()

    def _on_hdr_changed(self, data: dict):
        """Live reaction to HDR toggle or intensity slider change."""
        if not isinstance(data, dict):
            return
        enabled = bool(data.get("enabled", False))
        from src.vitre_shell.services.brightness import brightness_service
        intensity = int(data.get("intensity", getattr(brightness_service, "hdr_intensity", 75)))
        if hasattr(self, "night_light_overlay") and self.night_light_overlay:
            self.night_light_overlay.set_hdr_intensity(intensity)
            self.night_light_overlay.set_hdr_mode(enabled)
            self.night_light_overlay.sync_geometry()
            if enabled or brightness_service.night_light_enabled:
                self.night_light_overlay.show()
                self._raise_night_light_if_active()
            else:
                self.night_light_overlay.hide()
            self.night_light_overlay.update()

    def _start_shell_ipc_listener(self):
        """Starts Unix domain socket server for shell commands (theme transitions, overlays, etc.)."""
        try:
            import socket
            import threading
            runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
            for sp in [os.path.join(runtime, "vitre-shell.sock"), "/tmp/vitre-shell.sock"]:
                try:
                    if os.path.exists(sp):
                        os.unlink(sp)
                except Exception:
                    pass
            sock_path = os.path.join(runtime, "vitre-shell.sock")
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.bind(sock_path)
            except Exception:
                sock_path = "/tmp/vitre-shell.sock"
                if os.path.exists(sock_path):
                    try:
                        os.unlink(sock_path)
                    except Exception:
                        pass
                s.bind(sock_path)
            s.listen(10)
            s.settimeout(1.0)
            self._ipc_socket = s
            self._ipc_thread = threading.Thread(
                target=self._ipc_listener_loop, daemon=True
            )
            self._ipc_thread.start()
        except Exception as exc:
            logger.debug(f"vitre-shell.sock server not started: {exc}")

    def _ipc_listener_loop(self):
        """Background thread receiving commands from external Vitre apps."""
        import socket
        while getattr(self, "_ipc_socket", None):
            try:
                conn, _ = self._ipc_socket.accept()
                raw = conn.recv(1024).decode("utf-8").strip()
                try:
                    conn.sendall(b"OK\n")
                except Exception:
                    pass
                conn.close()
                if not raw:
                    continue
                if raw.startswith("THEME:"):
                    parts = raw.split(":")
                    target_mode = parts[1].strip().lower()
                    pos = None
                    if len(parts) >= 3 and "," in parts[2]:
                        coords = parts[2].split(",")
                        try:
                            pos = QPoint(int(coords[0]), int(coords[1]))
                        except Exception:
                            pos = None
                    QTimer.singleShot(0, lambda m=target_mode, p=pos: self.set_theme(m, trigger_pos=p, force_animate=True))
                elif raw.startswith("LANG:"):
                    lang_code = raw.split(":", 1)[1].strip()
                    QTimer.singleShot(0, lambda: self._on_language_changed(lang_code))
                elif raw.startswith("ICON_THEME:"):
                    theme_id = raw.split(":", 1)[1].strip()
                    QTimer.singleShot(0, lambda: self._on_shell_icon_theme_changed(theme_id))
                elif raw.startswith("NIGHTLIGHT:"):
                    parts = raw.split(":")
                    try:
                        enabled = bool(int(parts[1]))
                        temperature = int(parts[2])
                    except (IndexError, ValueError):
                        continue
                    QTimer.singleShot(
                        0,
                        self,
                        lambda e=enabled, t=temperature: self._apply_night_light_from_ipc(e, t),
                    )
                elif raw.startswith("TOGGLE_THEME"):
                    parts = raw.split(":")
                    pos = None
                    if len(parts) >= 2 and "," in parts[1]:
                        coords = parts[1].split(",")
                        try:
                            pos = QPoint(int(coords[0]), int(coords[1]))
                        except Exception:
                            pos = None
                    QTimer.singleShot(0, lambda p=pos: self.toggle_theme(trigger_pos=p))
                elif raw.startswith("MEDIA:"):
                    action = raw.split(":", 1)[1].strip().lower()
                    QTimer.singleShot(0, lambda a=action: self._handle_media_ipc(a))
            except (socket.timeout, OSError):
                continue
            except Exception:
                break

    def _on_session_logout(self, _data=None):
        """Allows the desktop shell surface to close during an explicit session logout."""
        self._allow_shell_close = True
        self.close()

    def closeEvent(self, event):
        """Cleanly shuts down shell services, saves shortcut positions, and exits QApplication.

        Spontaneous window close events (such as platform-level Alt+F4 when the
        desktop surface itself has focus) are ignored so the shell never exits
        to a black screen during normal desktop use.
        """
        if not getattr(self, "_allow_shell_close", False) and "--windowed" not in sys.argv and "-w" not in sys.argv:
            event.ignore()
            self._close_active_window()
            return
        if hasattr(self, "_ipc_socket") and self._ipc_socket:
            try:
                sock = self._ipc_socket
                self._ipc_socket = None
                sock.close()
                runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
                sock_path = os.path.join(runtime, "vitre-shell.sock")
                if os.path.exists(sock_path):
                    os.unlink(sock_path)
            except Exception:
                pass
        if hasattr(self, "night_light_overlay") and self.night_light_overlay:
            try:
                self.night_light_overlay.close()
            except Exception:
                pass
        try:
            if hasattr(self, "bridge") and self.bridge:
                self.bridge.stop()
        except Exception:
            pass
        if hasattr(self, "shortcuts") and self.shortcuts:
            try:
                self.shortcuts.save_shortcut_positions()
            except Exception:
                pass
        if hasattr(self, "window_manager") and self.window_manager:
            try:
                for c in list(self.window_manager.containers):
                    c.close_window()
            except Exception:
                pass
        event.accept()
        QApplication.quit()


VitreDesktop = Desktop


def main():
    import signal
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    from src.vitre_shell.app import VitreShellApp
    shell_app = VitreShellApp()
    exit_code = shell_app.run()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()

