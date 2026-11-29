# -*- coding: utf-8 -*-
"""
Vitre Desktop - System Theme Synchronizer
Syncs Vitre UI theme (dark/light) to external GTK, Qt6ct, FreeDesktop portal and Arvit compositor.
Sources all stylesheets and color schemes directly from `src.vitre_ui.styles`.
Executes in background thread by default to guarantee zero-latency UI thread responsiveness.
"""

import os
import shutil
import socket
import subprocess
import threading
from pathlib import Path


def _sync_system_theme_worker(mode: str):
    """Worker function executing disk writes, gsettings, and Arvit IPC."""
    mode = str(mode or "dark").lower()
    is_dark = (mode == "dark")
    color_scheme = "prefer-dark" if is_dark else "prefer-light"
    gtk_theme = "Adwaita-dark" if is_dark else "Adwaita"
    icon_theme = "papirus-dark" if is_dark else "Papirus"

    # 1. Export unified stylesheets, color palettes and configurations from Vitre UI
    try:
        from src.vitre_ui.styles import export_system_themes
        export_system_themes(mode=mode)
    except Exception:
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


def _send_shell_ipc(msg: str) -> bool:
    """Sends a single command line to the running vitre-shell IPC socket."""
    if not msg.endswith("\n"):
        msg += "\n"

    runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    paths = [
        os.path.join(runtime, "vitre-shell.sock"),
        "/tmp/vitre-shell.sock"
    ]
    for sock_path in paths:
        s = None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.5)
            s.connect(sock_path)
            s.sendall(msg.encode("utf-8"))
            s.close()
            return True
        except Exception:
            if s:
                try:
                    s.close()
                except Exception:
                    pass
            continue
    return False


def request_shell_theme_transition(mode: str, trigger_pos: object = None) -> bool:
    """Sends IPC command to vitre_shell to execute full-screen theme ripple from trigger_pos."""
    msg = f"THEME:{mode}"
    if trigger_pos is not None and hasattr(trigger_pos, "x") and hasattr(trigger_pos, "y"):
        try:
            msg += f":{int(trigger_pos.x())},{int(trigger_pos.y())}"
        except Exception:
            pass
    return _send_shell_ipc(msg)


def request_shell_night_light(enabled: bool, temperature: int = 4500) -> bool:
    """Applies Night Light immediately in the shell process (avoids config-poll races)."""
    return _send_shell_ipc(f"NIGHTLIGHT:{1 if enabled else 0}:{int(temperature)}")


def sync_system_theme(mode: str, async_exec: bool = True):
    """
    Synchronizes dark/light theme mode across GTK, Qt6ct, portal and Arvit compositor.
    Runs asynchronously in a background thread by default so the UI never stutters.
    """
    if async_exec:
        t = threading.Thread(target=_sync_system_theme_worker, args=(mode,), daemon=True)
        t.start()
        return
    _sync_system_theme_worker(mode)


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


__all__ = ["sync_system_theme", "request_shell_theme_transition", "request_shell_night_light"]
