"""
LinOS Control Center (Settings Application)
Standalone system settings application for LinOS.
"""

import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.linos_shell.core.config import config
from src.linos_shell.services.wallpaper_service import wallpaper_service
from src.linos_shell.services.audio import audio_service
from src.linos_shell.services.network import network_service
from src.linos_shell.services.system_info import system_info_service


def show_cli_settings():
    print("=" * 60)
    print("  ⚙️ LinOS Kontrol Merkezi & Sistem Ayarları")
    print("=" * 60)
    stats = system_info_service.get_stats()
    print(f"İşletim Sistemi : {stats['os_name']}")
    print(f"Kernel Sürümü   : {stats['kernel']}")
    print(f"Hostname        : {stats['hostname']}")
    print(f"Bellek Kullanımı: {stats['mem_used_mb']}MB / {stats['mem_total_mb']}MB (%{stats['mem_percent']})")
    print(f"Çalışma Süresi  : {stats['uptime']}")
    print("-" * 60)
    print(f"Aktif Duvar Kağıdı: {wallpaper_service.current_wallpaper}")
    print(f"Ses Seviyesi      : %{audio_service.volume} (Mute: {audio_service.is_muted})")
    print(f"Ağ Bağlantısı     : {network_service.ssid} (%{network_service.signal_strength})")
    print("=" * 60)


if __name__ == "__main__":
    show_cli_settings()
