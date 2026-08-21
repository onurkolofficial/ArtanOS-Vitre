"""
LinOS Desktop Environment - Main Shell Server & Launcher
Starts the system backend services and serves the modern LinOS Shell interface.
"""

import sys
import os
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

UI_DIR = Path(__file__).resolve().parent / "ui"


class QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_ROOT), **kwargs)

    def log_message(self, format, *args):
        # Quiet down standard HTTP asset logging
        pass


def run_server(port: int = 8080):
    handler = QuietHTTPHandler
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"[LinOS Shell] Masaüstü ortamı sunucusu http://127.0.0.1:{port}/src/linos_shell/ui/index.html adresinde aktif.")
        httpd.serve_forever()


def main():
    parser = argparse.ArgumentParser(description="LinOS Desktop Environment Shell")
    parser.add_argument("--port", type=int, default=8080, help="HTTP Port for LinOS Shell UI")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--preview", action="store_true", help="Launch in preview mode")
    args = parser.parse_args()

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
    if not args.no_browser:
        print(f"[LinOS Shell] Tarayıcı veya Wayland kabuğu başlatılıyor: {url}")
        webbrowser.open(url)

    try:
        server_thread.join()
    except KeyboardInterrupt:
        print("\n[LinOS Shell] Masaüstü ortamı kapatıldı.")


if __name__ == "__main__":
    main()
