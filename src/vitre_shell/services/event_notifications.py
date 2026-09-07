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
from src.vitre_shell.i18n import _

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

        self._subscribe_events()

    def _is_all_events_enabled(self) -> bool:
        return bool(config.get("notifications.allEvents", False))

    def _is_in_grace_period(self) -> bool:
        return (time.time() - self._startup_time) < self._startup_grace_period

    def _notify(self, summary: str, body: str = "", icon: str = "preferences-system-notifications", timeout_ms: int = 10000, urgency: int = 1, force: bool = False):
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
                urgency=urgency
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
                    summary=_("Yeni Klasör Oluşturuldu"),
                    body=_("'{name}' klasörü oluşturuldu").format(name=name) if name else _("Yeni klasör oluşturuldu"),
                    icon="folder"
                )
            else:
                self._notify(
                    summary=_("Yeni Dosya Oluşturuldu"),
                    body=_("'{name}' belgesi oluşturuldu").format(name=name) if name else _("Yeni dosya oluşturuldu"),
                    icon="file_text"
                )
        elif action in ("delete", "trash"):
            names = data.get("names", [])
            permanent = data.get("permanent", False)
            count = data.get("count", len(names))
            if count == 1 and names:
                name = names[0]
                if permanent:
                    self._notify(
                        summary=_("Öğe Silindi"),
                        body=_("'{name}' kalıcı olarak silindi").format(name=name),
                        icon="trash"
                    )
                else:
                    self._notify(
                        summary=_("Çöp Kutusuna Taşındı"),
                        body=_("'{name}' çöp kutusuna taşındı").format(name=name),
                        icon="trash"
                    )
            elif count > 1:
                if permanent:
                    self._notify(
                        summary=_("{count} Öğe Silindi").format(count=count),
                        body=_("{count} dosya kalıcı olarak silindi").format(count=count),
                        icon="trash"
                    )
                else:
                    self._notify(
                        summary=_("{count} Öğe Çöpe Taşındı").format(count=count),
                        body=_("{count} dosya çöp kutusuna taşındı").format(count=count),
                        icon="trash"
                    )

    def _on_theme_changed(self, mode: str):
        if mode == self._last_theme:
            return
        self._last_theme = mode
        if mode == "dark":
            self._notify(
                summary=_("Tema Değiştirildi"),
                body=_("Karanlık tema etkinleştirildi"),
                icon="moon"
            )
        else:
            self._notify(
                summary=_("Tema Değiştirildi"),
                body=_("Aydınlık tema etkinleştirildi"),
                icon="sun"
            )

    def _on_wallpaper_changed(self, data: Any):
        curr = data.get("path", "") if isinstance(data, dict) else str(data)
        if curr and curr == self._last_wallpaper:
            return
        self._last_wallpaper = curr
        self._notify(
            summary=_("Duvar Kağıdı Değiştirildi"),
            body=_("Yeni masaüstü arka planı uygulandı"),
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
                    "performance": _("Performans (Maksimum Hız)"),
                    "balanced": _("Dengeli"),
                    "power-saver": _("Güç Tasarrufu")
                }
                prof_str = name_map.get(profile, profile.capitalize())
                icon_name = "zap" if profile == "performance" else ("battery_charging" if profile == "power-saver" else "battery")
                self._notify(
                    summary=_("Güç Modu Değiştirildi"),
                    body=_("{profile} moduna geçildi").format(profile=prof_str),
                    icon=icon_name,
                    force=True
                )

    def _on_language_changed(self, lang_code: str):
        lang_names = {
            "tr": "Türkçe (Türkiye)",
            "en": "English (United States)",
            "de": "Deutsch (Deutschland)",
            "fr": "Français (France)",
            "es": "Español (España)",
            "az": "Azərbaycan dili",
        }
        lang_name = lang_names.get(lang_code, lang_code.upper())
        self._notify(
            summary=_("Sistem Dili Değiştirildi"),
            body=_("Görüntüleme dili '{lang}' olarak ayarlandı").format(lang=lang_name),
            icon="globe"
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
                        summary=_("Wi-Fi Açıldı"),
                        body=_("Kablosuz ağlar taranıyor..."),
                        icon="wifi"
                    )
                else:
                    self._notify(
                        summary=_("Wi-Fi Kapatıldı"),
                        body=_("Kablosuz bağlantı devre dışı bırakıldı"),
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
                            summary=_("Wi-Fi Bağlandı"),
                            body=_("'{ssid}' ağına bağlanıldı").format(ssid=ssid) if ssid and ssid != "Kapalı" else _("Kablosuz ağa bağlanıldı"),
                            icon="wifi"
                        )
                    elif conn_type == "ethernet":
                        self._notify(
                            summary=_("Kablolu Bağlantı"),
                            body=_("Ethernet kablosu takıldı ve ağa bağlanıldı"),
                            icon="network"
                        )
                elif not wifi_toggled:
                    if self._last_net_type == "wifi":
                        self._notify(
                            summary=_("Wi-Fi Bağlantısı Kesildi"),
                            body=_("Kablosuz ağ bağlantısı sonlandırıldı"),
                            icon="wifi"
                        )
                    elif self._last_net_type == "ethernet":
                        self._notify(
                            summary=_("Kablo Bağlantısı Kesildi"),
                            body=_("Ethernet kablosu çıkarıldı"),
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
                        summary=_("Bluetooth Açıldı"),
                        body=_("Aygıt araması başlatıldı"),
                        icon="bluetooth"
                    )
                else:
                    bt_toggled_off = True
                    self._notify(
                        summary=_("Bluetooth Kapatıldı"),
                        body=_("Bluetooth adaptörü kapatıldı"),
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
                        summary=_("Bluetooth Cihazı Bağlandı"),
                        body=_("'{device}' başarıyla bağlandı").format(device=dev),
                        icon="bluetooth"
                    )
                for dev in disconnected:
                    self._notify(
                        summary=_("Bluetooth Bağlantısı Kesildi"),
                        body=_("'{device}' bağlantısı kesildi").format(device=dev),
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
                    "dual": _("Çift Panel (Üst Panel + Rıhtım)"),
                    "dock": _("Yalnızca Rıhtım (Dock)"),
                    "classic": _("Klasik Panel")
                }
                m_str = mode_names.get(value, str(value).capitalize())
                self._notify(
                    summary=_("Panel Modu Değiştirildi"),
                    body=_("{mode} düzeni uygulandı").format(mode=m_str),
                    icon="layout"
                )

        # 2. Panel Settings (dockFloating, dockWidth, topFloating, panelPos, appAlign)
        elif key_path in (
            "panel.dockFloating", "panel.dockWidth", "panel.topFloating",
            "panel.panelPos", "panel.appAlign", "dock.size", "dock.position"
        ):
            self._notify(
                summary=_("Panel Ayarları Güncellendi"),
                body=_("Panel düzeni ve görsel yerleşimi güncellendi"),
                icon="sliders"
            )

        # 3. Blur & Transparency Toggle
        elif key_path == "theme.blurEnabled":
            if value != self._last_blur:
                self._last_blur = value
                if value:
                    self._notify(
                        summary=_("Bulanıklık Efekti"),
                        body=_("Bulanıklık ve şeffaflık efektleri açıldı"),
                        icon="eye"
                    )
                else:
                    self._notify(
                        summary=_("Bulanıklık Efekti"),
                        body=_("Bulanıklık efektleri kapatıldı (Performans)"),
                        icon="eye_off"
                    )

        # 4. Locale change via config
        elif key_path == "locale":
            self._on_language_changed(str(value))


# Global singleton
event_notifications = EventNotificationManager()
