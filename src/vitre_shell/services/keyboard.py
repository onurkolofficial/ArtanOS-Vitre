# -*- coding: utf-8 -*-
"""Keyboard layout application and persistence helpers.

Vitre stores the selected layout as ``keyboard.layout`` (e.g. ``tr-q``,
``en-us``).  This module translates those IDs to XKB names, applies them to the
running Arvit/Wayland session (or X11 as a fallback), and can persist the
system-wide default through ``localectl``.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Tuple

# Vitre layout ID -> (XKB layout, XKB variant)
XKB_LAYOUTS = {
    "tr-q": ("tr", ""),
    "tr-f": ("tr", "f"),
    "en-us": ("us", ""),
    "de-de": ("de", ""),
    "fa": ("ir", ""),
    "ar": ("ara", ""),
    "ru": ("ru", ""),
    "fr": ("fr", ""),
    "es": ("es", ""),
    "ko": ("kr", "kr104"),
    "hi": ("in", "bolnagri"),
    "th": ("th", ""),
    "zh": ("cn", ""),
    "ja": ("jp", ""),
}


def xkb_names(layout_id: str) -> Tuple[str, str]:
    """Returns the XKB ``(layout, variant)`` pair for a Vitre layout ID."""
    return XKB_LAYOUTS.get(str(layout_id or "").strip(), ("us", ""))


def is_wayland_session() -> bool:
    """Best-effort Wayland detection without importing Qt."""
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    qpa = (os.environ.get("QT_QPA_PLATFORM") or "").lower()
    return "wayland" in qpa


def _arvit_socket_path() -> str:
    runtime = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    for candidate in (os.path.join(runtime, "arvit.sock"), "/tmp/arvit.sock"):
        if Path(candidate).exists():
            return candidate
    return ""


def apply_via_arvit(layout_id: str, timeout: float = 0.5) -> bool:
    """Applies a keymap through the Arvit control socket (native Wayland)."""
    sock_path = _arvit_socket_path()
    if not sock_path:
        return False

    xkb_layout, xkb_variant = xkb_names(layout_id)
    command = f"KEYMAP:{xkb_layout}"
    if xkb_variant:
        command += f":{xkb_variant}"

    sock = None
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.connect(sock_path)
        sock.sendall((command + "\n").encode("utf-8"))
        response = b""
        while b"\n" not in response:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response += chunk
        return response.decode("utf-8", errors="ignore").strip() == "OK"
    except Exception:
        return False
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def apply_via_setxkbmap(layout_id: str, timeout: float = 5.0) -> bool:
    """Applies the layout through setxkbmap (X11 / XWayland fallback)."""
    exe = shutil.which("setxkbmap")
    if not exe:
        return False

    xkb_layout, xkb_variant = xkb_names(layout_id)
    cmd = [exe, xkb_layout]
    if xkb_variant:
        cmd += ["-variant", xkb_variant]
    try:
        result = subprocess.run(
            cmd,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
        return result.returncode == 0
    except Exception:
        return False


def apply_keyboard_layout(layout_id: str) -> bool:
    """
    Applies the layout to the active session.

    On Wayland the compositor keymap is authoritative; calling setxkbmap there
    only changes XWayland and leaves native Wayland clients on the old layout.
    """
    if not str(layout_id or "").strip():
        return False

    if is_wayland_session():
        # If Arvit is present its keymap is authoritative. Do not report
        # success from setxkbmap (which only affects XWayland) and skip retries.
        if _arvit_socket_path():
            return apply_via_arvit(layout_id)
        return apply_via_setxkbmap(layout_id)

    if apply_via_setxkbmap(layout_id):
        return True
    return apply_via_arvit(layout_id)


def persist_keyboard_layout(layout_id: str) -> bool:
    """Persists the layout as the system default via localectl when available."""
    exe = shutil.which("localectl")
    if not exe:
        return False

    xkb_layout, xkb_variant = xkb_names(layout_id)
    commands = [[exe, "set-keymap", xkb_layout]]
    if xkb_variant:
        commands.append([exe, "set-x11-keymap", xkb_layout, "", xkb_variant])
    else:
        commands.append([exe, "set-x11-keymap", xkb_layout])

    success = True
    for cmd in commands:
        try:
            result = subprocess.run(
                cmd,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5.0,
            )
            success = success and result.returncode == 0
        except Exception:
            success = False
    return success


__all__ = [
    "XKB_LAYOUTS",
    "xkb_names",
    "is_wayland_session",
    "apply_via_arvit",
    "apply_via_setxkbmap",
    "apply_keyboard_layout",
    "persist_keyboard_layout",
]
