"""
Vitre Desktop Environment - Native Service Bridge
Connects the existing toolkit-agnostic Python services to the Qt event
loop. Instead of an HTTP server, the native shell imports the services
directly and either polls them on a timer or reacts to the shared event
bus (core/event_bus.py).
"""

from PySide6.QtCore import QObject, QTimer, Signal

from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus

from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.services.network import network_service
from src.vitre_shell.services.battery import battery_service
from src.vitre_shell.services.bluetooth import bluetooth_service
from src.vitre_shell.services.brightness import brightness_service
from src.vitre_shell.services.wallpaper_service import wallpaper_service
from src.vitre_shell.services.system_info import system_info_service
from src.vitre_shell.services.notifications import notification_service
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.services.event_notifications import event_notifications



class ServiceBridge(QObject):
    """Exposes a unified snapshot + live events to the Qt widgets."""

    snapshot_ready = Signal(dict)
    notification_popup = Signal(dict)
    notification_progress_update = Signal(dict)
    notification_dismiss = Signal(object)
    osd_show = Signal(dict)

    # Faz 0: poll bölme — hızlı döngü ucuz işler (config + sysfs pil),
    # yavaş döngü subprocess işleri (wpctl/nmcli) + snapshot yayını.
    # Görünüm/davranış değişmez, sadece ana-thread subprocess yükü ~3 kat azalır.
    FAST_POLL_MS = 1000
    SLOW_POLL_MS = 3000

    def __init__(self, parent=None, poll_ms: int = 1000):
        super().__init__(parent)
        self._poll_ms = poll_ms
        self._wire_bus()
        # Geriye uyumluluk: poll_ms testlerde (örn. 10000) yavaşlatma için
        # kullanılır; yavaş döngü ondan hızlı olmaz, hızlı döngü 1 sn'yi aşmaz.
        fast_ms = max(250, min(self.FAST_POLL_MS, int(poll_ms or self.FAST_POLL_MS)))
        slow_ms = max(self.SLOW_POLL_MS, int(poll_ms or self.SLOW_POLL_MS))
        # Hızlı döngü: ucuz işler (config + sysfs pil)
        self._fast_timer = QTimer(self)
        self._fast_timer.setInterval(fast_ms)
        self._fast_timer.timeout.connect(self.poll_fast)
        self._fast_timer.start()
        # Yavaş döngü: subprocess + snapshot
        self._slow_timer = QTimer(self)
        self._slow_timer.setInterval(slow_ms)
        self._slow_timer.timeout.connect(self.poll_slow)
        self._slow_timer.start()
        # Geriye uyumluluk: eski tek timer adı
        self._timer = self._slow_timer

    def stop(self):
        """Stops the recurring polling timers and active background services."""
        for name in ("_fast_timer", "_slow_timer"):
            t = getattr(self, name, None)
            try:
                if t is not None and t.isActive():
                    t.stop()
            except Exception:
                pass
        try:
            from src.vitre_shell.services.mirror_service import mirror_service
            if mirror_service.is_active:
                mirror_service.stop()
        except Exception:
            pass

    # ---- public API used by widgets ----
    def set_volume(self, value: int, show_osd: bool = False):
        # Varsayılan False — sadece klavye kısayolları True ile çağırır, slider/panel tekerleği OSD göstermez
        audio_service.set_volume(value, show_osd=show_osd)

    def toggle_mute(self, show_osd: bool = False):
        audio_service.toggle_mute(show_osd=show_osd)

    def set_brightness(self, value: int, show_osd: bool = False):
        brightness_service.set_brightness(value, show_osd=show_osd)

    def toggle_night_light(self) -> bool:
        new_state = not brightness_service.night_light_enabled
        brightness_service.set_night_light(new_state)
        return new_state

    def set_night_light(self, enabled: bool, temp_k: int = None):
        brightness_service.set_night_light(enabled, temp_k)

    def toggle_wifi(self, enabled: bool = None):
        network_service.toggle_wifi(enabled)

    def toggle_airplane_mode(self, enabled: bool = None):
        network_service.toggle_airplane_mode(enabled)

    def set_airplane_mode(self, enabled: bool):
        network_service.toggle_airplane_mode(enabled)

    def toggle_hotspot(self, enabled: bool = None) -> bool:
        return network_service.toggle_hotspot(enabled)

    def set_hotspot_config(self, ssid: str, password: str) -> bool:
        return network_service.set_hotspot_config(ssid, password)

    def toggle_mirror(self, enabled: bool = None) -> bool:
        from src.vitre_shell.services.mirror_service import mirror_service
        return mirror_service.toggle(enabled)

    def is_mirror_active(self) -> bool:
        from src.vitre_shell.services.mirror_service import mirror_service
        return mirror_service.is_active

    def get_mirror_url(self) -> str:
        from src.vitre_shell.services.mirror_service import mirror_service
        return mirror_service.stream_url

    def set_wallpaper(self, name_or_path: str):
        wallpaper_service.set_wallpaper(name_or_path)

    def next_wallpaper(self):
        wallpaper_service.next_wallpaper()

    def set_battery_profile(self, profile: str):
        battery_service.set_profile(profile)

    def toggle_bluetooth(self):
        bluetooth_service.toggle()

    def toggle_dnd(self):
        notification_service.toggle_dnd()

    def clear_notifications(self):
        notification_service.clear_all()

    def dismiss_notification(self, notification_id):
        """Dismisses one notification and keeps the service queue in sync."""
        notification_service.dismiss(notification_id)

    def show_notification(self, data: dict):
        """Shows a desktop notification popup."""
        if not isinstance(data, dict):
            return
        app_name = data.get("app_name", "ArtanOS")
        summary = data.get("summary", "")
        body = data.get("body", "")
        icon = data.get("icon", "")
        timeout_ms = data.get("timeout_ms", 10000)
        urgency = data.get("urgency", 1)
        reserved = {
            "app_name", "summary", "body", "icon", "timeout_ms", "urgency",
        }
        extra = {k: v for k, v in data.items() if k not in reserved}
        notification_service.notify(
            app_name=app_name,
            summary=summary,
            body=body,
            icon=icon,
            timeout_ms=timeout_ms,
            urgency=urgency,
            **extra,
        )

    def launch_app(self, app_id_or_exec: str, as_admin: bool = False) -> bool:
        from src.vitre_shell.services.cursor_service import cursor_service
        cursor_service.start_app_launch_animation(duration_ms=6000, app_name=app_id_or_exec)
        return apps_manager.launch(app_id_or_exec, as_admin=as_admin)

    def launch_app_as_admin(self, app_id_or_exec: str) -> bool:
        """Convenience for elevated launch."""
        return self.launch_app(app_id_or_exec, as_admin=True)

    def play_sound(self, sound_type: str) -> bool:
        """Plays a synthesized system sound tone (startup, notification, alert, trash, click, device, chime)."""
        return audio_service.play_sound(sound_type)

    def power_action(self, action: str):
        from src.vitre_shell.services.session import session_service
        if action == "poweroff":
            session_service.power_off()
        elif action == "reboot":
            session_service.reboot()
        elif action == "suspend":
            session_service.suspend()
        elif action == "logout":
            session_service.logout()
        elif action == "lock":
            session_service.lock_screen()
        elif action == "switch_user":
            session_service.switch_user()

    # ---- snapshot ----
    def snapshot(self) -> dict:
        try:
            return {
                "audio": {
                    "volume": audio_service.volume,
                    "muted": audio_service.is_muted,
                    "sink": audio_service.sink_name,
                },
                "network": {
                    "connected": network_service.is_connected,
                    "type": network_service.connection_type,
                    "ssid": network_service.ssid,
                    "wifi_connected": getattr(network_service, "wifi_connected", False),
                    "wifi_ssid": getattr(network_service, "wifi_ssid", ""),
                    "signal": network_service.signal_strength,
                    "wifi_enabled": network_service.wifi_enabled,
                    "has_wifi_hw": network_service.has_wifi_hw,
                    "has_ethernet_hw": network_service.has_ethernet_hw,
                    "ethernet_enabled": network_service.ethernet_enabled,
                    "ethernet_connected": network_service.ethernet_connected,
                    "ethernet_ip": network_service.ethernet_ip,
                    "ethernet_speed": network_service.ethernet_speed,
                    "airplane_mode": network_service.airplane_mode,
                    "hotspot_enabled": network_service.hotspot_enabled,
                    "hotspot_ssid": network_service.hotspot_ssid,
                    "hotspot_password": network_service.hotspot_password,
                },
                "battery": {
                    "percentage": battery_service.percentage,
                    "charging": battery_service.is_charging,
                    "present": battery_service.is_present,
                    "profile": battery_service.power_profile,
                },
                "bluetooth": {
                    "enabled": bluetooth_service.is_enabled,
                    "devices": bluetooth_service.devices,
                },
                "brightness": {
                    "brightness": brightness_service.brightness,
                    "value": brightness_service.brightness,
                    "night_light": brightness_service.night_light_enabled,
                    "night_light_temp": brightness_service.night_light_temp,
                    "hdr": brightness_service.hdr_enabled,
                },
                "wallpaper": {
                    "current": wallpaper_service.current_wallpaper,
                    "wallpapers": wallpaper_service.wallpapers,
                },
                "mirror": {
                    "enabled": getattr(__import__("src.vitre_shell.services.mirror_service", fromlist=["mirror_service"]).mirror_service, "is_active", False),
                    "url": getattr(__import__("src.vitre_shell.services.mirror_service", fromlist=["mirror_service"]).mirror_service, "stream_url", ""),
                    "clients": getattr(__import__("src.vitre_shell.services.mirror_service", fromlist=["mirror_service"]).mirror_service, "client_count", 0),
                    "resolution": getattr(__import__("src.vitre_shell.services.mirror_service", fromlist=["mirror_service"]).mirror_service, "resolution", "1920x1080"),
                },
                "system": system_info_service.get_stats(),
                "notifications": {
                    "active": notification_service.active_notifications,
                    "count": len(notification_service.history),
                    "dnd": notification_service.dnd_enabled,
                },
                "config": {
                    "theme_mode": config.get("theme.mode", "dark"),
                    "panel_mode": config.get("panel.mode", "bottom"),
                    "dock_enabled": config.get("dock.enabled", True),
                    "dock_position": config.get("dock.position", "bottom"),
                    "wallpaper": config.get("wallpaper.current", "wallpaper_3.jpg"),
                },
            }
        except Exception as e:
            return {"error": str(e)}

    def poll_fast(self):
        """Hızlı döngü: config + pil (sysfs, ucuz). Snapshot yayını yok."""
        try:
            config.check_for_external_changes()
            battery_service.refresh()
        except Exception:
            pass

    def poll_slow(self):
        """Yavaş döngü: ses/ağ (subprocess) + pil + snapshot yayını."""
        try:
            audio_service.refresh()
            network_service.refresh()
            battery_service.refresh()
        except Exception:
            pass
        self.snapshot_ready.emit(self.snapshot())

    def poll(self):
        """Geriye uyumluluk: tek çağrıda hızlı + yavaş döngü."""
        self.poll_fast()
        self.poll_slow()

    # ---- bus wiring ----
    def _wire_bus(self):
        for evt in ("audio_changed", "network_changed", "battery_changed",
                    "brightness_changed", "wallpaper_changed", "notifications_changed",
                    "bluetooth_changed", "night_light_changed", "hdr_changed", "mirror_changed"):
            bus.subscribe(evt, self._on_event)
        bus.subscribe("notification_popup", self._on_popup)
        bus.subscribe("notification_progress_update", self._on_progress_update)
        bus.subscribe("notification_dismiss", self._on_dismiss)
        bus.subscribe("osd_show", self._on_osd)
        bus.subscribe("file_op_toggle_pause", self._on_file_op_toggle_pause)
        bus.subscribe("file_op_cancel", self._on_file_op_cancel)

    def _on_event(self, *args, **kwargs):
        self.snapshot_ready.emit(self.snapshot())

    def _on_popup(self, notif: dict):
        self.notification_popup.emit(notif)
        try:
            if notif.get("sound", True) is False:
                return
            if not config.get("notifications.soundEnabled", True):
                return
            urgency = notif.get("urgency", 1)
            if urgency == 2:
                self.play_sound("alert")
            else:
                self.play_sound("notification")
        except Exception:
            pass

    def _on_progress_update(self, data: dict):
        self.notification_progress_update.emit(data)

    def _on_dismiss(self, data):
        nid = data.get("id", data.get("nid", 0)) if isinstance(data, dict) else int(data)
        self.notification_dismiss.emit(nid)

    def _send_file_op_command(self, action: str, op_id) -> bool:
        """Forwards toast pause/cancel actions to the vitre-files process."""
        import json
        import os
        import socket

        if os.name == "nt":
            return False
        path = os.path.join(
            os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "vitre-files-ops.sock"
        )
        if not os.path.exists(path):
            return False
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.35)
            s.connect(path)
            s.sendall(json.dumps({"action": action, "id": op_id}).encode("utf-8"))
            s.close()
            return True
        except Exception:
            return False

    def _on_file_op_toggle_pause(self, data):
        if isinstance(data, dict):
            self._send_file_op_command("toggle", data.get("id"))

    def _on_file_op_cancel(self, data):
        if isinstance(data, dict):
            self._send_file_op_command("cancel", data.get("id"))

    def _on_osd(self, data: dict):
        self.osd_show.emit(data)


# Backward-compatible alias
VitreBridge = ServiceBridge

