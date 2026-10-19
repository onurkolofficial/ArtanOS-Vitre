"""
Vitre Desktop Environment - Event Notification Manager
Listens for system events, settings modifications, and file operations.
Displays notifications according to the 'notifications.allEvents' configuration.
"""

import time
import logging
from typing import Any, Dict, Optional, Set
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.services.notifications import notification_service
from src.vitre_shell.core.i18n import _

logger = logging.getLogger("Artan Linux.EventNotifications")


class EventNotificationManager:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._startup_time = time.time()
        self._startup_grace_period = 2.0  # Suppress notifications during initial shell boot

        # State tracking to avoid repeat/echo notifications
        self._last_theme: Optional[str] = config.get("theme.mode", "dark")
        self._last_blur: Optional[bool] = config.get("theme.blurEnabled", True)
        self._last_panel_mode: Optional[str] = config.get("panel.mode", "dual")
        self._last_wallpaper: Optional[str] = config.get("wallpaper.current", "")
        self._last_power_profile: Optional[str] = None
        self._last_wifi_enabled: Optional[bool] = None
        self._last_net_connected: Optional[bool] = None
        self._last_net_type: Optional[str] = None
        self._last_bt_enabled: Optional[bool] = None
        self._last_bt_connected_devices: Set[str] = set()
        self._last_language: Optional[str] = config.get("locale", "tr")
        self._last_language_time: float = 0.0

        self._subscribe_events()

    def _is_all_events_enabled(self) -> bool:
        return bool(config.get("notifications.allEvents", False))

    def _is_in_grace_period(self) -> bool:
        return (time.time() - self._startup_time) < self._startup_grace_period

    def _notify(self, summary: str, body: str = "", icon: str = "preferences-system-notifications", timeout_ms: int = 10000, urgency: int = 1, force: bool = False, is_setting_change: bool = True):
        if self._is_in_grace_period():
            return
        if not force and not self._is_all_events_enabled():
            return

        try:
            notification_service.notify(
                app_name="Artan Linux",
                summary=summary,
                body=body,
                icon=icon,
                timeout_ms=timeout_ms,
                urgency=urgency,
                is_setting_change=is_setting_change
            )
        except Exception as e:
            logger.error(f"Failed to post event notification: {e}", exc_info=True)

    def _subscribe_events(self):
        # 1. Bus events
        bus.subscribe("file_event", self._on_file_event)
        bus.subscribe("theme_changed", self._on_theme_changed)
        bus.subscribe("wallpaper_changed", self._on_wallpaper_changed)
        bus.subscribe("battery_changed", self._on_battery_changed)
        bus.subscribe("network_changed", self._on_network_changed)
        bus.subscribe("bluetooth_changed", self._on_bluetooth_changed)
        bus.subscribe("language_changed", self._on_language_changed)

        # 2. Config observations
        config.subscribe(self._on_config_changed)

    # ----------------------------------------------------------------------- #
    # Event Handlers
    # ----------------------------------------------------------------------- #
    def _on_file_event(self, data: Dict[str, Any]):
        action = data.get("action")
        if action == "create":
            ftype = data.get("type", "file")
            name = data.get("name", "")
            if ftype == "folder":
                self._notify(
                    summary=_("New Folder Created"),
                    body=_("Folder '{name}' created").format(name=name) if name else _("New folder created"),
                    icon="folder",
                    is_setting_change=False
                )
            else:
                self._notify(
                    summary=_("New File Created"),
                    body=_("File '{name}' created").format(name=name) if name else _("New file created"),
                    icon="file_text",
                    is_setting_change=False
                )
        elif action in ("delete", "trash"):
            names = data.get("names", [])
            permanent = data.get("permanent", False)
            count = data.get("count", len(names))
            if count == 1 and names:
                name = names[0]
                if permanent:
                    self._notify(
                        summary=_("Item Deleted"),
                        body=_("'{name}' permanently deleted").format(name=name),
                        icon="trash",
                        is_setting_change=False
                    )
                else:
                    self._notify(
                        summary=_("Moved to Trash"),
                        body=_("'{name}' moved to trash").format(name=name),
                        icon="trash",
                        is_setting_change=False
                    )
            elif count > 1:
                if permanent:
                    self._notify(
                        summary=_("{count} Items Deleted").format(count=count),
                        body=_("{count} files permanently deleted").format(count=count),
                        icon="trash",
                        is_setting_change=False
                    )
                else:
                    self._notify(
                        summary=_("{count} Items Moved to Trash").format(count=count),
                        body=_("{count} files moved to trash").format(count=count),
                        icon="trash",
                        is_setting_change=False
                    )

    def _on_theme_changed(self, mode: str):
        if mode == self._last_theme:
            return
        self._last_theme = mode
        if mode == "dark":
            self._notify(
                summary=_("Theme Changed"),
                body=_("Dark theme activated"),
                icon="moon"
            )
        else:
            self._notify(
                summary=_("Theme Changed"),
                body=_("Light theme activated"),
                icon="sun"
            )

    def _on_wallpaper_changed(self, data: Any):
        curr = data.get("path", "") if isinstance(data, dict) else str(data)
        if curr and curr == self._last_wallpaper:
            return
        self._last_wallpaper = curr
        self._notify(
            summary=_("Wallpaper Changed"),
            body=_("New desktop background applied"),
            icon="image"
        )

    def _on_battery_changed(self, data: Dict[str, Any]):
        profile = data.get("profile")
        # Power profile notification ALWAYS shown (force=True per user requirement)
        if profile and profile != self._last_power_profile:
            prev = self._last_power_profile
            self._last_power_profile = profile
            if prev is not None:  # Don't notify on initial query
                name_map = {
                    "performance": _("Performance (Maximum Speed)"),
                    "balanced": _("Balanced"),
                    "power-saver": _("Power Saver")
                }
                prof_str = name_map.get(profile, profile.capitalize())
                icon_name = "zap" if profile == "performance" else ("battery_charging" if profile == "power-saver" else "battery")
                self._notify(
                    summary=_("Power Profile Changed"),
                    body=_("Switched to {profile} mode").format(profile=prof_str),
                    icon=icon_name,
                    force=True
                )

    def _on_language_changed(self, lang_code: str):
        now = time.time()
        # Suppress notification if language hasn't actually changed
        if hasattr(self, "_last_language") and self._last_language == lang_code:
            return
        self._last_language = lang_code
        self._last_language_time = now

        lang_names = {
            "tr": "Türkçe (Türkiye)",
            "en": "English (United States)",
            "pt": "Português (Brasil)",
            "es": "Español (España)",
            "de": "Deutsch (Deutschland)",
            "fr": "Français (France)",
            "ru": "Русский (Россия)",
            "az": "Azərbaycan dili",
            "nl": "Nederlands (Nederland)",
            "pl": "Polski (Polska)",
            "zh": "中文 (简体)",
            "ja": "日本語",
            "ko": "한국어",
            "ar": "العربية",
            "fa": "فارسی",
            "sv": "Svenska",
            "no": "Norsk",
            "cs": "Čeština",
            "id": "Bahasa Indonesia",
            "ro": "Română",
            "sk": "Slovenčina",
            "hr": "Hrvatski",
            "sr": "Српски",
            "bs": "Bosanski",
            "uz": "Oʻzbekcha",
            "ky": "Кыргызча",
            "hi": "हिन्दी",
            "sl": "Slovenščina",
            "sq": "Shqip",
            "th": "ไทย",
            "el": "Ελληνικά",
            "da": "Dansk",
            "fil": "Wikang Filipino",
            "hu": "Magyar",
            "ur": "اردو",
            "la": "Latina",
        }
        lang_name = lang_names.get(lang_code, lang_code.upper())
        self._notify(
            summary=_("System Language Changed"),
            body=_("Display language set to '{lang}'").format(lang=lang_name),
            icon="globe",
            force=True
        )

    def _on_network_changed(self, data: Dict[str, Any]):
        wifi_en = data.get("wifi_enabled")
        connected = data.get("connected")
        conn_type = data.get("type")
        ssid = data.get("ssid", "")

        # Wi-Fi toggle event
        wifi_toggled = False
        if wifi_en is not None and self._last_wifi_enabled is not None:
            if wifi_en != self._last_wifi_enabled:
                self._last_wifi_enabled = wifi_en
                wifi_toggled = True
                if wifi_en:
                    self._notify(
                        summary=_("Wi-Fi Turned On"),
                        body=_("Scanning wireless networks..."),
                        icon="wifi"
                    )
                else:
                    self._notify(
                        summary=_("Wi-Fi Turned Off"),
                        body=_("Wireless connection disabled"),
                        icon="wifi"
                    )
        elif wifi_en is not None:
            self._last_wifi_enabled = wifi_en

        # Connection status event (skip disconnect toast if wifi was just toggled off)
        if connected is not None and self._last_net_connected is not None:
            if connected != self._last_net_connected or (connected and conn_type != self._last_net_type):
                if connected:
                    if conn_type == "wifi":
                        self._notify(
                            summary=_("Wi-Fi Connected"),
                            body=_("Connected to '{ssid}'").format(ssid=ssid) if ssid and ssid != "Kapalı" else _("Connected to wireless network"),
                            icon="wifi"
                        )
                    elif conn_type == "ethernet":
                        self._notify(
                            summary=_("Wired Connection"),
                            body=_("Ethernet cable connected and network established"),
                            icon="network"
                        )
                elif not wifi_toggled:
                    if self._last_net_type == "wifi":
                        self._notify(
                            summary=_("Wi-Fi Disconnected"),
                            body=_("Wireless network connection terminated"),
                            icon="wifi"
                        )
                    elif self._last_net_type == "ethernet":
                        self._notify(
                            summary=_("Wired Connection Disconnected"),
                            body=_("Ethernet cable unplugged"),
                            icon="network"
                        )
        self._last_net_connected = connected
        self._last_net_type = conn_type

    def _on_bluetooth_changed(self, data: Dict[str, Any]):
        enabled = data.get("enabled")
        devices = data.get("devices", [])

        # Bluetooth toggle
        bt_toggled_off = False
        if enabled is not None and self._last_bt_enabled is not None:
            if enabled != self._last_bt_enabled:
                self._last_bt_enabled = enabled
                if enabled:
                    self._notify(
                        summary=_("Bluetooth Turned On"),
                        body=_("Device search started"),
                        icon="bluetooth"
                    )
                else:
                    bt_toggled_off = True
                    self._notify(
                        summary=_("Bluetooth Turned Off"),
                        body=_("Bluetooth adapter turned off"),
                        icon="bluetooth"
                    )
        elif enabled is not None:
            self._last_bt_enabled = enabled

        # Device connection check (only when bluetooth is on and wasn't just toggled off)
        if enabled and not bt_toggled_off:
            curr_connected = {d.get("name") or d.get("mac") for d in devices if d.get("connected")}
            if self._last_bt_connected_devices is not None:
                new_connected = curr_connected - self._last_bt_connected_devices
                disconnected = self._last_bt_connected_devices - curr_connected
                for dev in new_connected:
                    self._notify(
                        summary=_("Bluetooth Device Connected"),
                        body=_("'{device}' connected successfully").format(device=dev),
                        icon="bluetooth"
                    )
                for dev in disconnected:
                    self._notify(
                        summary=_("Bluetooth Device Disconnected"),
                        body=_("'{device}' disconnected").format(device=dev),
                        icon="bluetooth"
                    )
            self._last_bt_connected_devices = curr_connected
        else:
            self._last_bt_connected_devices = set()

    def _on_config_changed(self, key_path: str, value: Any):
        # 1. Panel Mode
        if key_path == "panel.mode":
            if value != self._last_panel_mode:
                self._last_panel_mode = value
                mode_names = {
                    "dual": _("Dual Panel (Top Panel + Dock)"),
                    "dock": _("Dock Only"),
                    "classic": _("Classic Panel")
                }
                m_str = mode_names.get(value, str(value).capitalize())
                self._notify(
                    summary=_("Panel Mode Changed"),
                    body=_("{mode} layout applied").format(mode=m_str),
                    icon="layout"
                )

        # 2. Panel Settings (dockFloating, dockWidth, topFloating, panelPos, appAlign)
        elif key_path in (
            "panel.dockFloating", "panel.dockWidth", "panel.topFloating",
            "panel.panelPos", "panel.appAlign", "dock.size", "dock.position"
        ):
            self._notify(
                summary=_("Panel Settings Updated"),
                body=_("Panel layout and visual arrangement updated"),
                icon="sliders"
            )

        # 3. Blur & Transparency Toggle
        elif key_path == "theme.blurEnabled":
            if value != self._last_blur:
                self._last_blur = value
                if value:
                    self._notify(
                        summary=_("Blur Effect"),
                        body=_("Blur and transparency effects enabled"),
                        icon="eye"
                    )
                else:
                    self._notify(
                        summary=_("Blur Effect"),
                        body=_("Blur effects disabled (Performance)"),
                        icon="eye_off"
                    )



# Global singleton
event_notifications = EventNotificationManager()
