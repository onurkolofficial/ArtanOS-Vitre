"""
Artan Linux Control Center & Settings Application (Vitre Ayarlar)
Entry point for launching the native Qt6 / PySide6 settings control center.
"""

import sys
import os
import argparse
from pathlib import Path

# Suppress Qt font database OpenType script warnings (e.g. script 11 Arabic/Persian font warnings)
if "QT_LOGGING_RULES" not in os.environ:
    os.environ["QT_LOGGING_RULES"] = "qt.text.font.db=false"
elif "qt.text.font.db=false" not in os.environ["QT_LOGGING_RULES"]:
    os.environ["QT_LOGGING_RULES"] += ";qt.text.font.db=false"

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QLoggingCategory
from PySide6.QtGui import QIcon

QLoggingCategory.setFilterRules("qt.text.font.db=false\nqt.text.font.db.warning=false")

from src.vitre_settings.window import SettingsWindow
from src.vitre_shell.core.config import config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.i18n import set_language, is_rtl
from src.vitre_shell.services.system_info import system_info_service
from src.vitre_shell.services.wallpaper_service import wallpaper_service
from src.vitre_shell.services.audio import audio_service
from src.vitre_shell.services.network import network_service
from src.vitre_shell.services.cursor_service import install_global_cursor_filter


def print_cli_summary():
    """Print quick system stats to standard output."""
    print("=" * 60)
    print("  Artan Linux Kontrol Merkezi & Sistem Ayarları")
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
    print(f"Ağ Bağlantısı     : {network_service.ssid} (Wi-Fi: {network_service.wifi_enabled})")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Artan Linux Native Settings Control Center")
    parser.add_argument(
        "-t", "--tab",
        default="home",
        help="Açılacak başlangıç sekmesi (home, network, bluetooth, appearance, desktop, panels, display, mouse, power, sound, language, datetime, users, about)"
    )
    parser.add_argument(
        "--app",
        default=None,
        help="Doğrudan açılacak uygulama kimliği (app id)"
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Grafik arayüz yerine terminal özetini yazdır"
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version="Vitre Settings 1.0.0.202611 (Karakurt)"
    )

    args = parser.parse_args()

    if args.cli:
        print_cli_summary()
        return 0

    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
    # The compositor derives a window's app id from the desktop file name.
    # Without this the shell sees a window called "python3", and every dock
    # lookup, window preview and focus highlight misses it.
    app.setApplicationName("vitre-settings")
    app.setDesktopFileName("vitre-settings.desktop")

    from src.vitre_ui.core.application import SingleInstanceGuard
    guard = SingleInstanceGuard("vitre-settings", app)
    if not guard.check_and_bind(sys.argv, os.getcwd()):
        return 0

    set_language(config.get("locale", "auto"))
    if is_rtl():
        QApplication.setLayoutDirection(Qt.RightToLeft)
    else:
        QApplication.setLayoutDirection(Qt.LeftToRight)

    theme = Theme(config)
    theme.apply(app)

    install_global_cursor_filter(app)

    start_tab = "apps" if args.app else args.tab
    window = SettingsWindow(start_tab=start_tab, app_id=args.app)
    window.show()

    def _handle_incoming_settings(forwarded_args, cwd):
        if window.isMinimized():
            window.showNormal()
        window.show()
        window.raise_()
        window.activateWindow()
        if forwarded_args:
            try:
                sub_p = argparse.ArgumentParser()
                sub_p.add_argument("-t", "--tab", default=None)
                sub_p.add_argument("--app", default=None)
                p_args, _ = sub_p.parse_known_args(forwarded_args)
                if p_args.app:
                    window.open_app_detail(p_args.app)
                elif p_args.tab:
                    window.navigate_to(p_args.tab)
            except Exception:
                pass

    guard.message_received.connect(_handle_incoming_settings)
    app.aboutToQuit.connect(guard.close)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
