# -*- coding: utf-8 -*-
"""
Vitre Desktop - System Theme Synchronizer
Syncs Vitre UI theme (dark/light) to external GTK, Qt6ct, FreeDesktop portal and Arvit compositor.
Sources all stylesheets and color schemes directly from `src.vitre_ui.styles`.
"""

import os
import shutil
import socket
import subprocess
from pathlib import Path


def sync_system_theme(mode: str):
    """
    Synchronizes dark/light theme mode across:
    1. GTK3 / GTK4 / Libadwaita (directly renders and writes styles & settings from vitre_ui.styles)
    2. Qt6ct (exports dynamic stylesheets, color schemes and sets active configuration)
    3. GNOME / FreeDesktop portal settings (gsettings color-scheme, gtk-theme & icon-theme)
    4. Arvit compositor (via IPC THEME:dark / THEME:light)
    """
    mode = str(mode or "dark").lower()
    is_dark = (mode == "dark")
    color_scheme = "prefer-dark" if is_dark else "prefer-light"
    gtk_theme = "Adwaita-dark" if is_dark else "Adwaita"
    icon_theme = "papirus-dark" if is_dark else "Papirus"

    # 1. Export unified stylesheets, color palettes and configurations from Vitre UI
    try:
        from src.vitre_ui.styles import export_system_themes
        export_system_themes(mode=mode)
    except Exception as e:
        pass

    # 2. GTK / GNOME Portal via gsettings
    if shutil.which("gsettings"):
        for key, val in (
            ("color-scheme", color_scheme),
            ("gtk-theme", gtk_theme),
            ("icon-theme", icon_theme)
        ):
            try:
                subprocess.run(
                    ["gsettings", "set", "org.gnome.desktop.interface", key, val],
                    timeout=0.3, capture_output=True
                )
            except Exception:
                pass

    # 3. Arvit Compositor SSD
    try:
        from src.vitre_shell.services.external_windows import external_windows_service
        sent = external_windows_service._send_arvit(f"THEME:{mode}\n")
        if not sent:
            _direct_send_arvit(f"THEME:{mode}\n")
    except Exception:
        _direct_send_arvit(f"THEME:{mode}\n")


def _direct_send_arvit(msg: str) -> bool:
    """Direct fallback to send IPC command to Arvit socket."""
    for sock_path in [
        os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "arvit.sock"),
        "/tmp/arvit.sock"
    ]:
        if os.path.exists(sock_path):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.settimeout(0.3)
                s.connect(sock_path)
                s.sendall(msg.encode("utf-8"))
                s.close()
                return True
            except Exception:
                pass
    return False
