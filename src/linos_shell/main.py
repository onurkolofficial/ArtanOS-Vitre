"""
LinOS Desktop Environment - Main Shell Server & Launcher
Starts the system backend services and serves the modern LinOS Shell interface.
"""

import sys
import os
import json
import argparse
import webbrowser
import http.server
import socketserver
import threading
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.linos_shell.core.config import config
from src.linos_shell.core.event_bus import bus
from src.linos_shell.services.audio import audio_service
from src.linos_shell.services.network import network_service
from src.linos_shell.services.bluetooth import bluetooth_service
from src.linos_shell.services.battery import battery_service
from src.linos_shell.services.brightness import brightness_service
from src.linos_shell.services.notifications import notification_service
from src.linos_shell.services.apps_manager import apps_manager
from src.linos_shell.services.system_info import system_info_service
from src.linos_shell.services.wallpaper_service import wallpaper_service
from src.linos_shell.services.session import session_service

UI_DIR = Path(__file__).resolve().parent / "ui"


def build_state() -> dict:
    """Snapshot of every backend service, serialized for the web shell."""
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
            "signal": network_service.signal_strength,
            "wifi_enabled": network_service.wifi_enabled,
            "networks": network_service.available_networks,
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
        },
        "wallpaper": {
            "current": wallpaper_service.current_wallpaper,
            "wallpapers": wallpaper_service.wallpapers,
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
            "wallpaper": config.get("wallpaper.current", "wallpaper_3.jpg"),
        },
    }


class ShellHTTPHandler(http.server.SimpleHTTPRequestHandler):
    """Serves the static UI and a small JSON API bridging the Python services."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_ROOT), **kwargs)

    def log_message(self, format, *args):
        # Quiet down standard HTTP asset logging
        pass

    # ---- helpers ----
    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return {}

    # ---- routing ----
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/state":
            try:
                self._send_json({"ok": True, "state": build_state()})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return
        if path == "/api/apps":
            self._send_json({"ok": True, "apps": apps_manager.apps, "categories": apps_manager.categories})
            return
        if path == "/api/wifi/scan":
            self._send_json({"ok": True, "networks": network_service.scan_wifi()})
            return
        # Fall back to static file serving
        super().do_GET()

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/"):
            self._send_json({"ok": False, "error": "Not an API endpoint"}, status=404)
            return
        try:
            self._route_action(path, self._read_json_body())
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)

    def _route_action(self, path: str, body: dict):
        if path == "/api/audio/volume":
            audio_service.set_volume(int(body.get("value", audio_service.volume)))
        elif path == "/api/audio/mute":
            audio_service.toggle_mute()
        elif path == "/api/brightness":
            brightness_service.set_brightness(int(body.get("value", brightness_service.brightness)))
        elif path == "/api/network/wifi/toggle":
            network_service.toggle_wifi()
        elif path == "/api/bluetooth/toggle":
            bluetooth_service.toggle()
        elif path == "/api/wallpaper/set":
            wallpaper_service.set_wallpaper(body.get("name", ""))
        elif path == "/api/wallpaper/next":
            wallpaper_service.next_wallpaper()
        elif path == "/api/battery/profile":
            battery_service.set_profile(body.get("profile", "balanced"))
        elif path == "/api/apps/launch":
            apps_manager.launch(body.get("app", ""))
        elif path == "/api/notifications/dnd":
            notification_service.toggle_dnd()
        elif path == "/api/notifications/clear":
            notification_service.clear_all()
        elif path == "/api/config/set":
            key, value = body.get("key"), body.get("value")
            if key:
                config.set(key, value)
        elif path == "/api/session":
            action = body.get("action", "")
            if action == "poweroff":
                session_service.power_off()
            elif action == "reboot":
                session_service.reboot()
            elif action == "suspend":
                session_service.suspend()
            elif action == "lock":
                session_service.lock_screen()
            elif action == "logout":
                session_service.logout()
            else:
                self._send_json({"ok": False, "error": f"Unknown session action: {action}"}, status=400)
                return
        else:
            self._send_json({"ok": False, "error": f"Unknown endpoint: {path}"}, status=404)
            return

        self._send_json({"ok": True, "state": build_state()})


class ThreadingShellServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def run_server(port: int = 8080):
    with ThreadingShellServer(("127.0.0.1", port), ShellHTTPHandler) as httpd:
        print(f"[LinOS Shell] Masaüstü ortamı sunucusu http://127.0.0.1:{port}/src/linos_shell/ui/index.html adresinde aktif.")
        httpd.serve_forever()


VALID_APPS = {"terminal", "store", "files", "sysmon", "settings", "calculator", "editor", "browser", "drivers"}


def main():
    parser = argparse.ArgumentParser(description="LinOS Desktop Environment Shell")
    parser.add_argument("--port", type=int, default=8080, help="HTTP Port for LinOS Shell UI")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--preview", action="store_true", help="Launch in preview mode")
    parser.add_argument("--app", type=str, default=None,
                        help="Launch directly into a specific LinOS app: " + ", ".join(sorted(VALID_APPS)))
    args = parser.parse_args()

    target_app = None
    if args.app:
        target_app = args.app.strip().lower()
        if target_app not in VALID_APPS:
            print(f"[LinOS Shell] Bilinmeyen uygulama: '{args.app}'. Geçerli olanlar: {', '.join(sorted(VALID_APPS))}")
            target_app = None

    print("=" * 60)
    print("  🚀 LinOS Desktop Environment (Debian Tabanlı Özel Masaüstü)")
    print("=" * 60)
    print(f"• Duvar kağıtları havuzu: {len(wallpaper_service.wallpapers)} adet bulundu")
    print(f"• Uygulama indeksi: {len(apps_manager.apps)} adet .desktop uygulaması hazır")
    print(f"• Ses servisi: PipeWire/wpctl/pamixer aktif (Ses: %{audio_service.volume})")
    print(f"• Ağ servisi: {network_service.ssid} (%{network_service.signal_strength})")
    print(f"• Pil durumu: %{battery_service.percentage}")
    print("=" * 60)

    # Start notification demonstration
    notification_service.notify(
        app_name="LinOS Shell",
        summary="Masaüstü Ortamı Başlatıldı",
        body="LinOS 1.0 Debian sistemi başarıyla hazırlandı.",
        icon="system-run"
    )

    # Start background server
    server_thread = threading.Thread(target=run_server, args=(args.port,), daemon=True)
    server_thread.start()

    url = f"http://127.0.0.1:{args.port}/src/linos_shell/ui/index.html"
    if target_app:
        url += f"?app={target_app}"
    if not args.no_browser:
        print(f"[LinOS Shell] Tarayıcı veya Wayland kabuğu başlatılıyor: {url}")
        webbrowser.open(url)

    try:
        server_thread.join()
    except KeyboardInterrupt:
        print("\n[LinOS Shell] Masaüstü ortamı kapatıldı.")


if __name__ == "__main__":
    main()
