"""
Top Panel and Panel Bar Widgets for Vitre Desktop Environment.
"""
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QApplication, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QDateTime, QDate, QRect, QRectF, QPoint, QEvent
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor, _normalize_pin_id
from src.vitre_shell.components.dock import DockAppButton, is_widget_valid

class BrandButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("brandBtn")
        self.setText("Artan")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Application Menu (Super)"))
        self.setIcon(SvgIconHelper.icon("artan", theme.text, 16))
        self.setIconSize(QSize(16, 16))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Application Menu (Super)"))
        except Exception:
            pass


class WorkspaceBar(QFrame):
    workspace_changed = Signal(int)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("workspaceBar")
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            active = workspace_service.active()
        except Exception:
            active = None
        if active is None:
            try:
                from src.vitre_shell.core.config import config
                active = int(config.get("workspaces.active", 0))
            except Exception:
                active = 0
        self._active_ws = active
        self.buttons = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(4)

        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            indices = list(workspace_service.indices())
        except Exception:
            indices = list(range(4))

        for i in indices:
            btn = QPushButton(str(i + 1))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _=False, idx=i: self.set_workspace(idx))
            layout.addWidget(btn)
            self.buttons.append(btn)

        self._refresh()

    def set_workspace(self, idx: int):
        # The compositor is authoritative: the bar only reflects the request
        # optimistically; workspace_changed fans out to the real switch.
        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            idx = workspace_service.clamp(idx)
        except Exception:
            idx = max(0, idx)
        if not (0 <= idx < len(self.buttons)):
            return
        if self._active_ws != idx:
            self._active_ws = idx
            self.workspace_changed.emit(idx)
            self._refresh()

    def set_active_index(self, idx: int):
        """Updates the active button indicator without emitting the workspace_changed signal."""
        if self._active_ws != idx and 0 <= idx < len(self.buttons):
            self._active_ws = idx
            self._refresh()

    def _refresh(self):
        for i, btn in enumerate(self.buttons):
            if i == self._active_ws:
                btn.setObjectName("wsBtnActive")
                btn.setFixedSize(28, 20)
            else:
                btn.setObjectName("wsBtn")
                btn.setFixedSize(20, 20)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


class ClockWidget(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("clockWidget")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Calendar & Clock"))

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        # Connect to event bus and VitreLocales for real-time format, config and language updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("clock_format_changed", self._on_format_changed)
            bus.subscribe("config_changed", self._on_config_changed)
            bus.subscribe("theme_changed", self._on_theme_changed)
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        self._tick()

    def closeEvent(self, event):
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_format_changed(self, *args):
        try:
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_language_changed(self, *args):
        try:
            from src.vitre_locales import _
            self.setToolTip(_("Calendar & Clock"))
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_config_changed(self, key=None, val=None, *args):
        try:
            if key is None or any(k in str(key).lower() for k in ("clock", "date", "panel", "time", "seconds")):
                self._tick()
        except (RuntimeError, Exception):
            pass

    def _on_theme_changed(self, *args):
        try:
            self._tick()
        except (RuntimeError, Exception):
            pass

    def _tick(self):
        try:
            now = QDateTime.currentDateTime()
            try:
                from src.vitre_shell.core.config import config
                show_sec = bool(config.get("panel.showSeconds", False))
                clock_fmt = str(config.get("panel.clockFormat", "24h"))
                date_fmt = str(config.get("panel.dateFormat", "dd.MM.yyyy"))
            except Exception:
                show_sec = bool(self.theme.config.get("panel.showSeconds", False)) if hasattr(self.theme, "config") else False
                clock_fmt = str(self.theme.config.get("panel.clockFormat", "24h")) if hasattr(self.theme, "config") else "24h"
                date_fmt = str(self.theme.config.get("panel.dateFormat", "dd.MM.yyyy")) if hasattr(self.theme, "config") else "dd.MM.yyyy"
            
            if clock_fmt == "12h":
                time_format = "hh:mm:ss AP" if show_sec else "hh:mm AP"
            else:
                time_format = "HH:mm:ss" if show_sec else "HH:mm"

            from src.vitre_locales import format_localized_date, format_localized_time
            date_str = format_localized_date(now, date_fmt)
            time_str = format_localized_time(now, time_format)
            self.setText(f"{time_str}  |  {date_str}")
        except (RuntimeError, Exception):
            pass


class StatusPill(QFrame):
    clicked = Signal()

    def __init__(self, theme, bridge, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.bridge = bridge
        self.setObjectName("statusPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Quick Settings & Control Center"))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(8)

        self._wifi_on = True
        self._airplane_mode = False
        self._hotspot_on = False
        self._bt_on = False
        self._vol = 65
        self._muted = False
        self._bat_present = True
        self._bat_pct = 88
        self._bat_charging = False

        # Alarm active icon (positioned at index 0, on the far left of Quick Settings)
        self.alarm_icon = QLabel()
        self.alarm_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.alarm_icon.hide()
        layout.addWidget(self.alarm_icon)

        # Wi-Fi icon
        self.wifi_icon = QLabel()
        self.wifi_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.wifi_icon)

        # Hotspot icon (visible only when mobile hotspot is active)
        self.hotspot_icon = QLabel()
        self.hotspot_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.hotspot_icon.hide()
        layout.addWidget(self.hotspot_icon)

        # Bluetooth icon
        self.bt_icon = QLabel()
        self.bt_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bt_icon)

        # Volume icon
        self.vol_icon = QLabel()
        self.vol_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.vol_icon)

        # Battery icon + percentage text
        self.bat_icon = QLabel()
        self.bat_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bat_icon)

        self.bat_label = QLabel("%88")
        self.bat_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bat_label)

        self._refresh_icons()
        self._check_alarm_state()

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("alarm_state_changed", self._set_alarm_visible)
        except Exception:
            pass

        # Watch clock storage file for any out-of-process modifications
        try:
            from PySide6.QtCore import QFileSystemWatcher
            from src.vitre_clock.models import ClockStorage
            self._clock_file_watcher = QFileSystemWatcher(self)
            cfg_file = str(ClockStorage.CONFIG_FILE)
            if ClockStorage.CONFIG_FILE.exists():
                self._clock_file_watcher.addPath(cfg_file)
            elif ClockStorage.CONFIG_FILE.parent.exists():
                self._clock_file_watcher.addPath(str(ClockStorage.CONFIG_FILE.parent))
            self._clock_file_watcher.fileChanged.connect(self._on_clock_storage_changed)
            self._clock_file_watcher.directoryChanged.connect(self._on_clock_storage_changed)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_clock_storage_changed(self, path=None):
        try:
            from src.vitre_clock.models import ClockStorage
            cfg_file = str(ClockStorage.CONFIG_FILE)
            if hasattr(self, "_clock_file_watcher") and ClockStorage.CONFIG_FILE.exists():
                if cfg_file not in self._clock_file_watcher.files():
                    self._clock_file_watcher.addPath(cfg_file)
        except Exception:
            pass
        self._check_alarm_state()

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Quick Settings & Control Center"))
            if getattr(self, "_hotspot_on", False):
                self.hotspot_icon.setToolTip(_("Hotspot"))
            if hasattr(self, "alarm_icon") and self.alarm_icon.isVisible():
                self.alarm_icon.setToolTip(_("Alarm"))
        except Exception:
            pass

    def _check_alarm_state(self):
        """Checks if any alarm is enabled in persistent storage and updates icon."""
        try:
            from src.vitre_clock.models import ClockStorage
            data = ClockStorage.load()
            has_active = any(bool(a.get("enabled", False)) for a in data.get("alarms", []))
        except Exception:
            has_active = False
        self._set_alarm_visible(has_active)

    def _set_alarm_visible(self, visible=None, *args, **kwargs):
        """Toggles visibility of the clock icon at the far left of StatusPill."""
        if not hasattr(self, "alarm_icon"):
            return
        if visible is None:
            self._check_alarm_state()
            return

        if isinstance(visible, dict):
            is_active = bool(visible.get("has_active", False) or visible.get("enabled", False))
        elif isinstance(visible, (list, tuple, set)):
            is_active = any(bool(x) for x in visible)
        else:
            is_active = bool(visible)

        if is_active:
            # Theme-compliant text color (white in dark mode, black in light mode)
            color = getattr(self.theme, "text", "#f8fafc") if self.theme else "#f8fafc"
            self.alarm_icon.setPixmap(SvgIconHelper.pixmap("clock", color, 14, fixed=True))
            self.alarm_icon.setToolTip(_("Alarm"))
            self.alarm_icon.show()
            self.alarm_icon.setVisible(True)
        else:
            self.alarm_icon.hide()
            self.alarm_icon.setVisible(False)
        self.update()

    def click(self):
        self.clicked.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.clicked.emit()
        else:
            super().mouseReleaseEvent(event)

    def update_theme(self):
        self._refresh_icons()
        self._check_alarm_state()
        self.update()

    def _refresh_icons(self):
        if getattr(self, "_airplane_mode", False):
            self.wifi_icon.setPixmap(
                SvgIconHelper.pixmap("airplane", self.theme.text, 14, fixed=True)
            )
            self.wifi_icon.setToolTip(_("Airplane Mode"))
        else:
            wifi_color = self.theme.text if self._wifi_on else self.theme.text_secondary
            self.wifi_icon.setPixmap(
                SvgIconHelper.pixmap("wifi" if self._wifi_on else "wifi_off", wifi_color, 14, fixed=True)
            )
            self.wifi_icon.setToolTip(_("Wi-Fi"))

        if getattr(self, "_hotspot_on", False):
            self.hotspot_icon.setPixmap(
                SvgIconHelper.pixmap("hotspot", self.theme.text, 14, fixed=True)
            )
            self.hotspot_icon.setToolTip(_("Hotspot"))
            self.hotspot_icon.show()
        else:
            self.hotspot_icon.hide()

        bt_color = self.theme.text if self._bt_on else self.theme.text_secondary
        self.bt_icon.setPixmap(
            SvgIconHelper.pixmap("bluetooth" if self._bt_on else "bluetooth_off", bt_color, 14, fixed=True)
        )
        self.bt_icon.setToolTip(_("Bluetooth"))
        if self._muted or self._vol == 0:
            vol_name = "volume_mute"
        elif self._vol < 40:
            vol_name = "volume_low"
        else:
            vol_name = "volume_high"
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 14, fixed=True))
        self.bat_icon.setPixmap(SvgIconHelper.pixmap("battery", self.theme.text, 14, fixed=True))

        if hasattr(self, "alarm_icon") and self.alarm_icon.isVisible():
            color = getattr(self.theme, "text", "#f8fafc") if self.theme else "#f8fafc"
            self.alarm_icon.setPixmap(SvgIconHelper.pixmap("clock", color, 14, fixed=True))

    def update_state(self, state: dict):
        # Faz 1: değer değişmediyse pahalı ikon render + label/layout işini atla.
        # (Her snapshot + bus olayında çağrılır; çoğu zaman hiçbir şey değişmez.)
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        airplane_mode = net.get("airplane_mode", False)
        hotspot_on = net.get("hotspot_enabled", False)

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        muted = aud.get("muted", False)
        vol = aud.get("volume", 65)

        bat = state.get("battery", {})
        bat_present = bat.get("present", True)
        bat_pct = bat.get("percentage", 88)
        bat_charging = bat.get("charging", False)

        sig = (wifi_on, airplane_mode, hotspot_on, bt_on, muted, vol, bat_present, bat_pct, bat_charging)
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        self._wifi_on = wifi_on
        self._airplane_mode = airplane_mode
        self._hotspot_on = hotspot_on
        self._bt_on = bt_on
        self._muted = muted
        self._vol = vol

        self._refresh_icons()

        self._bat_present = bat_present
        if self._bat_present:
            self._bat_pct = bat_pct
            self._bat_charging = bat_charging
            ch_suffix = " ⚡" if self._bat_charging else ""
            self.bat_label.setText(f"%{self._bat_pct}{ch_suffix}")
            self.bat_label.show()
            self.bat_icon.show()
        else:
            self.bat_icon.hide()
            self.bat_label.hide()


class TrayToggleButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("trayBtn")
        self.is_open = False
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("System Tray"))
        self.setIcon(SvgIconHelper.icon("chevron_up", theme.text, 14))
        self.setIconSize(QSize(14, 14))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("System Tray"))
        except Exception:
            pass

    def set_open(self, is_open: bool):
        self.is_open = is_open
        icon_name = "chevron_down" if is_open else "chevron_up"
        self.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))


class NotifBadgeButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("notifBtn")
        self._unread_count = 2
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Notification Center"))

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Notification Center"))
        except Exception:
            pass

    def set_unread(self, count: int):
        if self._unread_count != count:
            self._unread_count = count
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw Bell SVG
        bell_pm = SvgIconHelper.pixmap("bell", self.theme.text, 15)
        x = (self.width() - bell_pm.width()) // 2
        y = (self.height() - bell_pm.height()) // 2
        painter.drawPixmap(x, y, bell_pm)

        # Draw red dot if unread notifications exist
        if self._unread_count > 0:
            painter.setPen(QPen(QColor(self.theme.bg), 1.5))
            painter.setBrush(QBrush(QColor(self.theme.danger)))
            painter.drawEllipse(QRectF(self.width() - 8, 3, 6, 6))

        painter.end()


class GpuPill(QFrame):
    """
    Panel GPU indicator: vendor logo (nvidia/intel/amd) + live % / °C.
    Click → opens GPU settings window; right-click → driver manager.
    Hidden until first gpu_updated event.
    """
    clicked = Signal()
    rightClicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("gpuPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Graphics Driver"))
        self.setFixedHeight(26)
        # Flexible width: icon 16 + 2*padding + text
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.hide()

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 8, 2)
        lay.setSpacing(5)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        self.text_lbl = QLabel("--%", self)
        self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {theme.text};")
        lay.addWidget(self.text_lbl)

        self._vendor = None
        self._last_info = None
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("gpu_updated", self._on_gpu_updated)
        except Exception:
            pass
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.subscribe(self._on_config_changed)
        except Exception:
            pass
        self._refresh_icon()
        # Respect initial config
        try:
            from src.vitre_shell.core.config import config as _cfg2
            if not bool(_cfg2.get("panel.showGpuPill", True)):
                self.hide()
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Graphics Driver"))
        except Exception:
            pass

    def _vendor_icon(self, vendor) -> tuple:
        # Returns (icon_name, color)
        try:
            v = str(getattr(vendor, "value", vendor or "")).lower()
        except Exception:
            v = ""
        if v == "nvidia":
            return ("gpu_nvidia", "#76B900")
        if v == "intel":
            return ("gpu_intel", "#0071C5")
        if v == "amd":
            return ("gpu_amd", "#ED1C24")
        return ("gpu", self.theme.text if self.theme else "#38bdf8")

    def _refresh_icon(self):
        vendor = getattr(self, "_vendor", None)
        icon_name, color = self._vendor_icon(vendor)
        try:
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color, 14))
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value):
        try:
            if key_path == "panel.showGpuPill":
                if bool(value):
                    # Re-show if we have info already
                    if self._last_info is not None:
                        self._on_gpu_updated(self._last_info)
                    else:
                        self.hide()
                else:
                    self.hide()
        except Exception:
            pass

    def _show_context_menu(self, pos):
        try:
            from src.vitre_shell.qvitre.menu import QVitreMenu
            menu = QVitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Graphics Settings"), lambda: self.clicked.emit(), icon_name="wrench")
            menu.add_action(_("Open Driver Manager"), lambda: self.rightClicked.emit(), icon_name="driver")
            menu.addSeparator()
            menu.add_action(_("Gizle"), self._hide_pill, icon_name="eye_off")
            global_pos = self.mapToGlobal(pos)
            menu.exec(global_pos)
        except Exception:
            pass

    def _hide_pill(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.set("panel.showGpuPill", False)
        except Exception:
            self.hide()

    def _on_gpu_updated(self, info):
        try:
            # Respect user hide preference
            try:
                from src.vitre_shell.core.config import config as _cfg
                if not bool(_cfg.get("panel.showGpuPill", True)):
                    self._vendor = getattr(info, "vendor", None)
                    self._last_info = info
                    # Still update text for when re-enabled, but keep hidden
                    util = getattr(info, "utilization", 0.0)
                    temp = getattr(info, "temperature", 0.0)
                    name = getattr(info, "name", "")
                    self.text_lbl.setText(f"{util:.0f}% {temp:.0f}°")
                    self.setToolTip(f"{name}\n{util:.0f}% • {temp:.0f}°C • {getattr(info, 'vram_used_mb', 0)}/{getattr(info, 'vram_total_mb', 0)} MB")
                    self._refresh_icon()
                    self.hide()
                    return
            except Exception:
                pass
            self._vendor = getattr(info, "vendor", None)
            self._last_info = info
            util = getattr(info, "utilization", 0.0)
            temp = getattr(info, "temperature", 0.0)
            name = getattr(info, "name", "")
            # Text: "42% 58°"
            self.text_lbl.setText(f"{util:.0f}% {temp:.0f}°")
            self.setToolTip(f"{name}\n{util:.0f}% • {temp:.0f}°C • {getattr(info, 'vram_used_mb', 0)}/{getattr(info, 'vram_total_mb', 0)} MB")
            self._refresh_icon()
            if not self.isVisible():
                self.show()
            self.update()
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
        elif event.button() == Qt.RightButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.clicked.emit()
            event.accept()
        elif event.button() == Qt.RightButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.rightClicked.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def update_theme(self):
        self._refresh_icon()
        try:
            self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {self.theme.text};")
        except Exception:
            pass
        self.update()

    def closeEvent(self, event):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("gpu_updated", self._on_gpu_updated)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.unsubscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)


class MailPill(QFrame):
    """
    Panel Mail indicator: mail icon + unread count badge.
    Left-click -> opens Vitre Mail.
    Right-click -> context menu (Open, Compose, Check Mail, Hide).
    Shows in tray area of the panel.
    """
    clicked = Signal()
    rightClicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("mailPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Vitre Mail"))
        self.setFixedHeight(26)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 8, 2)
        lay.setSpacing(5)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        self.text_lbl = QLabel("", self)
        self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {theme.text};")
        self.text_lbl.hide()
        lay.addWidget(self.text_lbl)

        self._unread_count = 0
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("mail_tray_updated", self._on_mail_updated)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.subscribe(self._on_config_changed)
        except Exception:
            pass

        self._refresh_icon()

        # Query initial status if service is available
        try:
            from src.vitre_shell.services.mail_tray_service import get_mail_tray_service
            svc = get_mail_tray_service()
            if svc and svc.is_available():
                self._on_mail_updated(svc.get_status())
        except Exception:
            pass

        # Respect initial config
        try:
            from src.vitre_shell.core.config import config as _cfg2
            if not bool(_cfg2.get("panel.showMailPill", True)):
                self.hide()
        except Exception:
            pass

    def _on_language_changed(self, *args):
        try:
            tip = f"{_('Vitre Mail')} — {self._unread_count} {_('unread message')}" if self._unread_count > 0 else _("Vitre Mail")
            self.setToolTip(tip)
        except Exception:
            pass

    def _refresh_icon(self):
        try:
            color = "#38bdf8" if self._unread_count > 0 else (self.theme.text if self.theme else "#94a3b8")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("mail", color, 14))
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value):
        try:
            if key_path == "panel.showMailPill":
                if bool(value):
                    self.show()
                else:
                    self.hide()
        except Exception:
            pass

    def _show_context_menu(self, pos):
        try:
            from src.vitre_shell.qvitre.menu import QVitreMenu
            menu = QVitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Vitre Mail"), lambda: self.clicked.emit(), icon_name="mail")
            menu.add_action(_("Compose New Message"), self._on_compose, icon_name="edit")
            menu.add_action(_("Check Mail"), self._on_check_mail, icon_name="refresh")
            menu.addSeparator()
            menu.add_action(_("Gizle"), self._hide_pill, icon_name="eye_off")
            global_pos = self.mapToGlobal(pos)
            menu.exec(global_pos)
        except Exception:
            pass

    def _on_compose(self):
        try:
            desk = self.window()
            if desk is not None and hasattr(desk, "_hide_flyouts"):
                desk._hide_flyouts(animated=True)
            if hasattr(desk, "bridge") and hasattr(desk.bridge, "launch_app"):
                desk.bridge.launch_app("vitre-mail --compose")
        except Exception:
            pass

    def _on_check_mail(self):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("check_mail_requested")
        except Exception:
            pass

    def _hide_pill(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.set("panel.showMailPill", False)
        except Exception:
            self.hide()

    def _on_mail_updated(self, data):
        try:
            if isinstance(data, dict):
                self._unread_count = data.get("unread", 0)
                tip = data.get("tooltip", "Vitre Mail")
                self.setToolTip(tip)
            else:
                self._unread_count = 0
                self.setToolTip(_("Vitre Mail"))

            if self._unread_count > 0:
                self.text_lbl.setText(str(self._unread_count))
                self.text_lbl.show()
            else:
                self.text_lbl.hide()

            self._refresh_icon()

            # Respect hide preference
            try:
                from src.vitre_shell.core.config import config as _cfg
                if not bool(_cfg.get("panel.showMailPill", True)):
                    self.hide()
                    return
            except Exception:
                pass

            if not self.isVisible():
                self.show()
            self.update()
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() in (Qt.LeftButton, Qt.RightButton):
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.clicked.emit()
            event.accept()
        elif event.button() == Qt.RightButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.rightClicked.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def update_theme(self):
        if not self.theme:
            return
        self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {self.theme.text};")
        self._refresh_icon()
        self.update()

    def closeEvent(self, event):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("mail_tray_updated", self._on_mail_updated)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.unsubscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)


class Panel(QFrame):
    open_launcher = Signal()
    toggle_tray = Signal()
    toggle_quick_settings = Signal()
    toggle_calendar = Signal()
    toggle_notifications = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.variant = variant
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._vol = None

        if variant == "top":
            self.setObjectName("topPanel")
            self.height_hint = theme.panel_height
            self.setFixedHeight(self.height_hint)
        else:
            self.setObjectName("singleBottomPanel")
            self.height_hint = theme.dock_height
            self.setFixedHeight(self.height_hint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        # ==================== LEFT SECTION ====================
        self.brand_btn = BrandButton(theme, self)
        self.brand_btn.clicked.connect(self.open_launcher)
        layout.addWidget(self.brand_btn)

        if variant == "top":
            self.workspaces = WorkspaceBar(theme, self)
            layout.addWidget(self.workspaces)
            try:
                from src.vitre_shell.core.config import config
                hide_ws = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
                self.workspaces.setVisible(not hide_ws)
            except Exception:
                pass

        # ==================== CENTER SECTION ====================
        layout.addStretch(1)

        if variant == "top":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = QWidget(self)
            self.dock_container.setAcceptDrops(True)
            self.dock_container.installEventFilter(self)
            self.setAcceptDrops(True)
            self.dock_layout = QHBoxLayout(self.dock_container)
            self.dock_layout.setContentsMargins(0, 0, 0, 0)
            self.dock_layout.setSpacing(6)
            self._build_dock_apps()
            layout.addWidget(self.dock_container)

        layout.addStretch(1)

        # ==================== RIGHT SECTION ====================
        # GPU Vendor Pill (nvidia/intel/amd live % °C) — hidden until gpu_updated
        self.gpu_pill = GpuPill(theme, self)
        try:
            self.gpu_pill.clicked.connect(self._launch_gpu_settings_from_pill)
            self.gpu_pill.rightClicked.connect(self._launch_drivers_from_pill)
        except Exception:
            pass
        layout.addWidget(self.gpu_pill)

        # Mail Tray Pill (in-process background mail status & unread count)
        self.mail_pill = MailPill(theme, self)
        try:
            self.mail_pill.clicked.connect(self._launch_mail_from_pill)
            self.mail_pill.rightClicked.connect(self._launch_mail_from_pill)
        except Exception:
            pass
        layout.addWidget(self.mail_pill)

        # System Tray Chevron
        self.tray_btn = TrayToggleButton(theme, self)
        self.tray_btn.clicked.connect(self.toggle_tray)
        layout.addWidget(self.tray_btn)

        # Quick Status Pill
        self.status_pill = StatusPill(theme, bridge, self)
        self.status_pill.clicked.connect(self.toggle_quick_settings)
        layout.addWidget(self.status_pill)

        # Notification Bell
        self.notif_btn = NotifBadgeButton(theme, self)
        self.notif_btn.clicked.connect(self.toggle_notifications)
        layout.addWidget(self.notif_btn)

        if variant == "single_bottom":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)

        # Normalize every panel control to a uniform height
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
        # GPU pill height matches status pill inner
        if hasattr(self, "gpu_pill") and self.gpu_pill:
            self.gpu_pill.setFixedHeight(inner_h)
        if hasattr(self, "mail_pill") and self.mail_pill:
            self.mail_pill.setFixedHeight(inner_h)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

    def _find_desktop(self):
        try:
            w = self.window()
            if w is not None and hasattr(w, "_hide_flyouts"):
                return w
            # Fallback walk
            for top in __import__("PySide6.QtWidgets", fromlist=["QApplication"]).QApplication.topLevelWidgets():
                if hasattr(top, "_hide_flyouts") and hasattr(top, "tray_flyout"):
                    return top
        except Exception:
            pass
        return None

    def _launch_gpu_settings_from_pill(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                from PySide6.QtCore import QTimer
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-drivers --gpu-settings") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-drivers --gpu-settings")
        except Exception:
            pass

    def _launch_drivers_from_pill(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                from PySide6.QtCore import QTimer
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-drivers") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-drivers")
        except Exception:
            pass

    def _launch_mail_from_pill(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                from PySide6.QtCore import QTimer
                QTimer.singleShot(180, lambda: self.bridge.launch_app("vitre-mail") if hasattr(self.bridge, "launch_app") else None)
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-mail")
        except Exception:
            pass

    def _build_dock_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        
        app_map = {}
        for a in apps_manager.apps:
            app_map[a["id"]] = a
            app_map[f"{a['id']}.desktop"] = a

        matched_apps = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched_apps.append(app_map[pid])
            elif cleaned in app_map:
                matched_apps.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched_apps:
                            matched_apps.append(a)
                            break

        if not matched_apps:
            matched_apps = apps_manager.apps

        self.app_buttons = {}
        dock_icon_h = self.theme.dock_height - 6
        for app in matched_apps:
            btn = self._make_dock_button(app, dock_icon_h)
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

    def _resolve_drivers_app_icon(self, app: dict) -> dict:
        """Returns a copy of app dict with vendor-specific icon for vitre-drivers."""
        try:
            aid = str(app.get("id", "")).lower()
            if "driver" in aid:
                from src.vitre_shell.services.gpu_tray_service import get_drivers_icon_name
                vendor_icon = get_drivers_icon_name()
                if vendor_icon != "driver":
                    patched = dict(app)
                    patched["icon"] = vendor_icon
                    return patched
        except Exception:
            pass
        return app

    def _make_dock_button(self, app: dict, icon_h: int = None):
        app = self._resolve_drivers_app_icon(app)
        btn = DockAppButton(app, self.theme, self)
        if icon_h is not None:
            btn.setFixedSize(icon_h, icon_h)
        btn.clicked.connect(lambda _=False, b=btn, a=app: self._on_app_clicked(a.get("exec", ""), a.get("id", ""), button=b))
        return btn

    def _on_app_clicked(self, exec_name: str, app_id: str = "", button=None):
        # Dismiss any dock preview popup immediately on app launch or activation
        desktop = self.window()
        try:
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        if hasattr(self, "app_buttons") and self.app_buttons:
            for btn in list(self.app_buttons.values()):
                if is_widget_valid(btn):
                    try:
                        btn._preview_visible = False
                        btn.setDown(False)
                        if hasattr(btn, "_show_timer"):
                            btn._show_timer.stop()
                        btn.update()
                    except Exception:
                        pass

        base_exec = exec_name.split()[0] if exec_name else exec_name
        lookup_candidates = [c for c in (base_exec, exec_name, app_id) if c]

        was_active = getattr(button, "_is_active_at_press", None) if button else None

        if desktop and hasattr(desktop, "toggle_embedded_app"):
            for cand in lookup_candidates:
                if desktop.toggle_embedded_app(cand, was_active=was_active):
                    return

        target_launch = exec_name or app_id
        if desktop and hasattr(desktop, "bridge") and desktop.bridge and hasattr(desktop.bridge, "launch_app"):
            desktop.bridge.launch_app(target_launch)
        elif desktop and hasattr(desktop, "open_embedded_app"):
            desktop.open_embedded_app(target_launch)

    def _pinned_ids(self):
        try:
            return list(self.theme.config.get("dock.pinnedApps", []))
        except Exception:
            return []

    def is_pinned(self, app_id: str) -> bool:
        norm = _normalize_pin_id(app_id)
        return any(_normalize_pin_id(p) == norm for p in self._pinned_ids())

    def set_pinned(self, app_id: str, pin: bool):
        """Pins/unpins an app and syncs the visible buttons."""
        try:
            cfg = self.theme.config
        except Exception:
            return
        pinned = self._pinned_ids()
        norm = _normalize_pin_id(app_id)
        if pin:
            if not any(_normalize_pin_id(p) == norm for p in pinned):
                pinned.append(app_id)
        else:
            pinned = [p for p in pinned if _normalize_pin_id(p) != norm]
        try:
            cfg.set("dock.pinnedApps", pinned)
            cfg.save()
        except Exception:
            pass
        btn = self._find_button(app_id)
        if btn is not None:
            if pin:
                btn._transient = False
            elif btn.instance_count == 0:
                self._remove_button(app_id)
            else:
                btn._transient = True

    def _find_button(self, app_id: str):
        for btn in list(getattr(self, "app_buttons", {}).values()):
            try:
                if btn._matches_app(app_id):
                    return btn
            except Exception:
                continue
        return None

    def ensure_running_button(self, app_dict: dict):
        """Adds a transient button for a running app that has none. Returns the button."""
        aid = (app_dict or {}).get("id", "")
        if not aid:
            return None
        existing = self._find_button(aid)
        if existing is not None:
            return existing
        btn = self._make_dock_button(dict(app_dict), getattr(self.theme, "dock_height", 52) - 6)
        btn._transient = True
        self.dock_layout.addWidget(btn)
        self.app_buttons[aid] = btn
        btn.show()
        return btn

    def _remove_button(self, app_id: str) -> bool:
        target = None
        target_key = None
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if is_widget_valid(btn) and btn._matches_app(app_id):
                    target, target_key = btn, key
                    break
            except Exception:
                continue
        if target is None:
            return False
        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup is not None:
                if getattr(popup, "_anchor_widget", None) == target:
                    popup._anchor_widget = None
                    popup.hide()
        except Exception:
            pass
        try:
            self.dock_layout.removeWidget(target)
            target.hide()
            target.deleteLater()
        except Exception:
            pass
        try:
            del self.app_buttons[target_key]
        except KeyError:
            pass
        return True

    def prune_idle_transient_buttons(self):
        """Removes transient buttons that are neither pinned nor running."""
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if not is_widget_valid(btn):
                    self.app_buttons.pop(key, None)
                    continue
                if (getattr(btn, "_transient", False)
                        and btn.instance_count == 0
                        and not self.is_pinned(btn.app.get("id", ""))):
                    self._remove_button(btn.app.get("id", ""))
            except Exception:
                continue

    def eventFilter(self, watched, event):
        if hasattr(self, "dock_container") and watched is getattr(self, "dock_container", None):
            t = event.type()
            if t == QEvent.DragEnter:
                self.dragEnterEvent(event)
                return True
            elif t == QEvent.DragMove:
                self.dragMoveEvent(event)
                return True
            elif t == QEvent.Drop:
                self.dropEvent(event)
                return True
        return super().eventFilter(watched, event)

    def _pos_in_container(self, event) -> QPoint:
        if not hasattr(self, "dock_container"):
            return QPoint(0, 0)
        if hasattr(event, "globalPosition"):
            g_pos = event.globalPosition().toPoint()
        elif hasattr(event, "globalPos"):
            g_pos = event.globalPos()
        else:
            g_pos = self.mapToGlobal(event.pos())
        return self.dock_container.mapFromGlobal(g_pos)

    def dragEnterEvent(self, event):
        if hasattr(self, "dock_layout") and event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if hasattr(self, "dock_layout") and event.mimeData().hasFormat("application/x-vitre-shortcut"):
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self._pos_in_container(event)
                self.reorder_app_button(app_id, pos_in_c.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if hasattr(self, "dock_layout") and event.mimeData().hasFormat("application/x-vitre-shortcut"):
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                pos_in_c = self._pos_in_container(event)
                self.reorder_app_button(app_id, pos_in_c.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        if not hasattr(self, "app_buttons") or not hasattr(self, "dock_layout"):
            return
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            dragged_btn = self._find_button(app_id)
        if not dragged_btn:
            return

        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        current_idx = lay.indexOf(dragged_btn)
        if current_idx == -1:
            return

        btn_w = dragged_btn.width() if dragged_btn.width() > 0 else 42
        spacing = lay.spacing() if lay.spacing() >= 0 else 6
        slot_w = max(1, btn_w + spacing)

        target_idx = int((drop_x + (spacing / 2.0)) // slot_w)
        target_idx = max(0, min(count - 1, target_idx))

        if current_idx != target_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)

    def _save_dock_order(self):
        if not hasattr(self, "dock_layout"):
            return
        lay = self.dock_layout
        new_pinned = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if hasattr(w, "app"):
                if getattr(w, "_transient", False):
                    continue
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)
            try:
                self.theme.config.save()
            except Exception:
                pass

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def update_theme(self):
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
        self.update()

    def update_state(self, state: dict):
        if hasattr(self, "status_pill"):
            self.status_pill.update_state(state)
        if hasattr(self, "notif_btn"):
            notif = state.get("notifications", {})
            self.notif_btn.set_unread(notif.get("count", 2))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 65
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self._vol = new
        self.bridge.set_volume(new)

    def mousePressEvent(self, event):
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

