# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Panel Control Widgets
Individual controls and indicators displayed on top/bottom desktop panels:
- BrandButton: Application launcher menu trigger
- WorkspaceBar: Virtual workspace pager
- ClockWidget: Centered / right digital clock & calendar trigger
- StatusPill: Network, battery, audio volume summary pill
- TrayToggleButton: System tray chevron
- NotifBadgeButton: Notification bell and badge
- GpuPill: GPU utilization and temperature pill
- MailPill: In-process background mail status pill
"""
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QApplication, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QDateTime, QDate, QRect, QRectF, QPoint, QEvent
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import (
    VitreButton,
    VitreTheme,
    VitrePalette,
    Colors,
    VitreNotifBadgeButton,
    VitreClockWidget,
    VitreLayout,
    VitreCard,
    VitreLabel,
    VitreText,
)
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor, _normalize_pin_id
from src.vitre_shell.components.dock import DockAppButton, is_widget_valid

class BrandButton(VitreButton):
    def __init__(self, theme, parent=None):
        super().__init__(text="Artan", parent=parent, variant="ghost")
        self.theme = theme
        self.setObjectName("brandBtn")
        self.setText("Artan")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Application Menu (Super)"))
        self.setIcon(SvgIconHelper.icon("artan", theme.text, 16))
        self.setIconSize(QSize(16, 16))
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedWidth(78)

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

    def update_theme(self):
        self.setIcon(SvgIconHelper.icon("artan", self.theme.text, 16))
        self.update()


class WorkspaceBar(VitreCard):
    workspace_changed = Signal(int)

    def __init__(self, theme, parent=None):
        super().__init__(parent=parent, hoverable=True, radius=13.0)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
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

        layout = VitreLayout.horizontal(parent=self, spacing=4, margins=3)

        try:
            from src.vitre_shell.services.workspace_service import workspace_service
            indices = list(workspace_service.indices())
        except Exception:
            indices = list(range(4))

        for i in indices:
            btn = VitreButton(str(i + 1), parent=self, variant="ghost")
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_radius(self.height() / 2.0)

    def _refresh(self):
        for i, btn in enumerate(self.buttons):
            if i == self._active_ws:
                btn.setObjectName("wsBtnActive")
                btn.variant = "primary"
                btn.set_radius(10.0)
                btn.setFixedSize(28, 20)
            else:
                btn.setObjectName("wsBtn")
                btn.variant = "ghost"
                btn.set_radius(10.0)
                btn.setFixedSize(20, 20)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()


class ClockWidget(VitreClockWidget):
    """
    Panel clock and calendar trigger widget.
    Subclasses VitreClockWidget (Vitre UI) for hardware-accelerated glass styling,
    active hover states, theme reactivity, and localization.
    """
    def __init__(self, theme, parent=None):
        super().__init__(theme=theme, parent=parent)


class StatusPill(VitreCard):
    clicked = Signal()

    def __init__(self, theme, bridge, parent=None):
        self.theme = theme
        self.bridge = bridge
        self.is_open = False
        self._wifi_on = True
        self._airplane_mode = False
        self._hotspot_on = False
        self._bt_on = False
        self._connection_type = "wifi"
        self._connected = False
        self._wifi_connected = False
        self._signal = 0
        self._has_wifi_hw = True
        self._has_ethernet_hw = True
        self._ethernet_enabled = True
        self._vol = 65
        self._muted = False
        self._bat_present = True
        self._bat_pct = 88
        self._bat_charging = False
        self.alarm_icon = None
        self.wifi_icon = None
        self.hotspot_icon = None
        self.bt_icon = None
        self.vol_icon = None
        self.bat_icon = None
        self.bat_label = None

        super().__init__(parent=parent, radius=13.0)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("statusPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Quick Settings & Control Center"))

        layout = VitreLayout.horizontal(parent=self, spacing=8, margins=(10, 2, 10, 2))

        # Alarm active icon (positioned at index 0, on the far left of Quick Settings)
        self.alarm_icon = VitreLabel(parent=self)
        self.alarm_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.alarm_icon.hide()
        layout.addWidget(self.alarm_icon)

        # Wi-Fi icon
        self.wifi_icon = VitreLabel(parent=self)
        self.wifi_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.wifi_icon)

        # Hotspot icon (visible only when mobile hotspot is active)
        self.hotspot_icon = VitreLabel(parent=self)
        self.hotspot_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.hotspot_icon.hide()
        layout.addWidget(self.hotspot_icon)

        # Bluetooth icon
        self.bt_icon = VitreLabel(parent=self)
        self.bt_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bt_icon)

        # Volume icon
        self.vol_icon = VitreLabel(parent=self)
        self.vol_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.vol_icon)

        # Battery icon + percentage text
        self.bat_icon = VitreLabel(parent=self)
        self.bat_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.bat_icon)

        self.bat_label = VitreText("%88", parent=self)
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
            from src.vitre_clock.data.storage.clock_storage import ClockStorage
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

        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

    def _on_clock_storage_changed(self, path=None):
        try:
            from src.vitre_clock.data.storage.clock_storage import ClockStorage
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
            from src.vitre_clock.data.storage.clock_storage import ClockStorage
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_radius(self.height() / 2.0)

    def click(self):
        self.clicked.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            event.accept()
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if self.rect().contains(pos):
                self.clicked.emit()
        else:
            super().mouseReleaseEvent(event)

    def set_open(self, is_open: bool):
        self.is_open = is_open
        self.setProperty("active", "true" if is_open else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        if getattr(self, "bat_label", None) is None or getattr(self, "wifi_icon", None) is None:
            return
        col = getattr(palette, "text_primary", getattr(self.theme, "text", "#ffffff"))
        try:
            self.bat_label.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
        except Exception:
            pass
        self._refresh_icons()
        self._check_alarm_state()
        self.update()

    def update_theme(self):
        self.apply_palette(VitreTheme.current())

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("alarm_state_changed", self._set_alarm_visible)
        except Exception:
            pass
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _refresh_icons(self):
        pal = getattr(self, "_palette", VitreTheme.current())
        text_col = getattr(pal, "text_primary", getattr(self.theme, "text", "#ffffff"))
        sec_col = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))

        if getattr(self, "_airplane_mode", False):
            wifi_name = "airplane"
            wifi_color = text_col
            wifi_tip = _("Airplane Mode")
        elif (getattr(self, "_connection_type", "disconnected") == "ethernet"
              and getattr(self, "_connected", False)):
            wifi_name = "ethernet"
            wifi_color = text_col
            wifi_tip = _("Ethernet Connected")
        elif getattr(self, "_wifi_connected", False) and getattr(self, "_wifi_on", False) \
                and getattr(self, "_has_wifi_hw", True):
            wifi_name = SvgIconHelper.wifi_icon_name(
                getattr(self, "_signal", 0), connected=True, enabled=True
            )
            wifi_color = text_col
            wifi_tip = f"{_('Wi-Fi')} • %{getattr(self, '_signal', 0)}"
        elif getattr(self, "_wifi_on", False) and getattr(self, "_has_wifi_hw", True):
            # Wi-Fi is enabled but not associated: show the slashed Wi-Fi icon.
            wifi_name = "wifi_off"
            wifi_color = sec_col
            wifi_tip = _("Wi-Fi Disconnected")
        else:
            # No active Wi-Fi association and no connected Ethernet: slashed Wi-Fi.
            wifi_name = "wifi_off"
            wifi_color = sec_col
            wifi_tip = _("Wi-Fi")

        self._wifi_icon_name = wifi_name
        self.wifi_icon.setPixmap(SvgIconHelper.pixmap(wifi_name, wifi_color, 14, fixed=True))
        self.wifi_icon.setToolTip(wifi_tip)

        if getattr(self, "_hotspot_on", False):
            self.hotspot_icon.setPixmap(
                SvgIconHelper.pixmap("hotspot", text_col, 14, fixed=True)
            )
            self.hotspot_icon.setToolTip(_("Hotspot"))
            self.hotspot_icon.show()
        else:
            self.hotspot_icon.hide()

        bt_color = text_col if self._bt_on else sec_col
        self.bt_icon.setPixmap(
            SvgIconHelper.pixmap("bluetooth" if self._bt_on else "bluetooth_off", bt_color, 14, fixed=True)
        )
        self.bt_icon.setToolTip(_("Bluetooth"))
        vol_name = SvgIconHelper.volume_icon_name(self._vol, self._muted)
        self._vol_icon_name = vol_name
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, text_col, 14, fixed=True))
        self.bat_icon.setPixmap(SvgIconHelper.pixmap("battery", text_col, 14, fixed=True))

        if hasattr(self, "alarm_icon") and self.alarm_icon.isVisible():
            self.alarm_icon.setPixmap(SvgIconHelper.pixmap("clock", text_col, 14, fixed=True))

    def update_state(self, state: dict):
        # Phase 1: Skip expensive icon rendering and label/layout work if state hasn't changed.
        # (Called on every system snapshot and bus event; in most cases values are unchanged.)
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        wifi_connected = net.get("wifi_connected", False)
        try:
            signal = int(net.get("signal", 0) or 0)
        except (TypeError, ValueError):
            signal = 0
        has_wifi_hw = net.get("has_wifi_hw", True)
        has_ethernet_hw = net.get("has_ethernet_hw", True)
        ethernet_enabled = net.get("ethernet_enabled", True)
        airplane_mode = net.get("airplane_mode", False)
        hotspot_on = net.get("hotspot_enabled", False)
        conn_type = net.get("type", "wifi")
        connected = net.get("connected", False)

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        muted = aud.get("muted", False)
        vol = aud.get("volume", 65)

        bat = state.get("battery", {})
        bat_present = bat.get("present", True)
        bat_pct = bat.get("percentage", 88)
        bat_charging = bat.get("charging", False)

        sig = (wifi_on, wifi_connected, signal, has_wifi_hw, has_ethernet_hw,
               ethernet_enabled, airplane_mode, hotspot_on, bt_on, muted, vol,
               bat_present, bat_pct, bat_charging, conn_type, connected)
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        self._wifi_on = wifi_on
        self._wifi_connected = wifi_connected
        self._signal = signal
        self._has_wifi_hw = has_wifi_hw
        self._has_ethernet_hw = has_ethernet_hw
        self._ethernet_enabled = ethernet_enabled
        self._airplane_mode = airplane_mode
        self._hotspot_on = hotspot_on
        self._bt_on = bt_on
        self._muted = muted
        self._vol = vol
        self._connection_type = conn_type
        self._connected = connected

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


class TrayToggleButton(VitreButton):
    """
    System Tray toggle button in the desktop panel.
    Inherits from VitreButton for frosted glass acrylic styling, smooth hover states,
    and automatic theme responsiveness.
    """
    def __init__(self, theme, parent=None):
        super().__init__(variant="ghost", size="icon", parent=parent)
        self.theme = theme
        self.setObjectName("trayBtn")
        self.is_open = False
        self.setCheckable(True)
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("System Tray"))
        self._sync_state()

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

    def _sync_state(self):
        icon_name = "chevron_down" if getattr(self, "is_open", False) else "chevron_up"
        pal = getattr(self, "_palette", VitreTheme.current())
        col = getattr(pal, "text_primary", getattr(self.theme, "text", "#ffffff"))
        self.setIcon(SvgIconHelper.icon(icon_name, col, 14))
        self.setIconSize(QSize(14, 14))
        self.setChecked(bool(getattr(self, "is_open", False)))

    def set_open(self, is_open: bool):
        self.is_open = is_open
        self._sync_state()
        self.update()

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        self._sync_state()

    def update_theme(self):
        self._sync_state()
        self.update()


class NotifBadgeButton(VitreNotifBadgeButton):
    """
    Panel notification bell and unread badge button.
    Subclasses VitreNotifBadgeButton (Vitre UI) for native glass styling,
    hover highlights, and notification badge rendering.
    """
    def __init__(self, theme, parent=None):
        super().__init__(theme=theme, parent=parent)


class GpuPill(VitreCard):
    """
    Panel GPU indicator: vendor logo (nvidia/intel/amd) + live % / °C.
    Click → opens GPU settings window; right-click → driver manager.
    Hidden until first gpu_updated event.
    """
    clicked = Signal()
    rightClicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent=parent, radius=13.0)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.theme = theme
        self.setObjectName("gpuPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Graphics Driver"))
        self.setFixedHeight(26)
        # Flexible width: icon 16 + 2*padding + text
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.hide()

        lay = VitreLayout.horizontal(parent=self, spacing=5, margins=(6, 2, 8, 2))

        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        self.text_lbl = VitreText("--%", parent=self)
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

        try:
            VitreTheme.subscribe(self.apply_palette)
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
            from src.vitre_ui import VitreMenu
            menu = VitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Graphics Settings"), lambda: self.clicked.emit(), icon_name="wrench")
            menu.add_action(_("Open Driver Manager"), lambda: self.rightClicked.emit(), icon_name="driver")
            menu.addSeparator()
            menu.add_action(_("Hide"), self._hide_pill, icon_name="eye_off")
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

    def apply_palette(self, palette: VitrePalette):
        if not palette or getattr(self, "text_lbl", None) is None:
            return
        col = getattr(palette, "text_primary", getattr(self.theme, "text", "#ffffff"))
        try:
            self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
        except Exception:
            pass
        self._refresh_icon()
        self.update()

    def update_theme(self):
        self._refresh_icon()
        try:
            self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {self.theme.text};")
        except Exception:
            pass
        self.update()

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_radius(self.height() / 2.0)


class MailPill(VitreCard):
    """
    Panel Mail indicator: mail icon + unread count badge.
    Left-click -> opens Vitre Mail.
    Right-click -> context menu (Open, Compose, Check Mail, Hide).
    Shows in tray area of the panel.
    """
    clicked = Signal()
    rightClicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent=parent, radius=13.0)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.theme = theme
        self.setObjectName("mailPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Vitre Mail"))
        self.setFixedHeight(26)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        lay = VitreLayout.horizontal(parent=self, spacing=5, margins=(6, 2, 8, 2))

        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(16, 16)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        self.text_lbl = VitreText("", parent=self)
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

        try:
            VitreTheme.subscribe(self.apply_palette)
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
            from src.vitre_ui import VitreMenu
            menu = VitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Vitre Mail"), lambda: self.clicked.emit(), icon_name="mail")
            menu.add_action(_("Compose New Message"), self._on_compose, icon_name="edit")
            menu.add_action(_("Check Mail"), self._on_check_mail, icon_name="refresh")
            menu.addSeparator()
            menu.add_action(_("Hide"), self._hide_pill, icon_name="eye_off")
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

    def apply_palette(self, palette: VitrePalette):
        if not palette or getattr(self, "text_lbl", None) is None:
            return
        col = getattr(palette, "text_primary", getattr(self.theme, "text", "#ffffff"))
        try:
            self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
        except Exception:
            pass
        self._refresh_icon()
        self.update()

    def update_theme(self):
        if not self.theme:
            return
        self.text_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {self.theme.text};")
        self._refresh_icon()
        self.update()

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.set_radius(self.height() / 2.0)



__all__ = [
    "BrandButton",
    "WorkspaceBar",
    "ClockWidget",
    "StatusPill",
    "TrayToggleButton",
    "NotifBadgeButton",
    "GpuPill",
    "MailPill",
]
