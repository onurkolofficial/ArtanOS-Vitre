"""Compositor-level wallpaper fallback.

The session starts ``swaybg`` before the PySide6 Shell is ready, which keeps
the desktop from flashing black during startup.  The Shell then paints its
own wallpaper layer and used to kill ``swaybg``.  Killing it meant that any
transient Shell repaint (theme switch, panel rebuild, compositor restart)
exposed whatever was underneath — usually black or a stale default.

Keep the fallback alive and pointed at the wallpaper the user actually
selected.  The Shell layer still owns the visible desktop; ``swaybg`` is just
the safety net behind it.
"""

import logging
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from ..core.config import config

logger = logging.getLogger("ArtanOS.Swaybg")

_VALID_MODES = {"fill", "fit", "stretch", "center", "tile"}


def _is_wayland_session() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) or (
        os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
    )


def _swaybg_instances():
    """Returns ``[(pid, image_path), ...]`` for running swaybg processes."""
    instances = []
    if sys.platform == "win32":
        return instances
    proc_root = Path("/proc")
    if not proc_root.exists():
        return instances
    try:
        own_uid = os.getuid()
    except Exception:
        own_uid = None
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if own_uid is not None and entry.stat().st_uid != own_uid:
                continue
            raw = (entry / "cmdline").read_bytes()
        except Exception:
            continue
        args = [part.decode("utf-8", "ignore") for part in raw.split(b"\0") if part]
        if not args:
            continue
        if Path(args[0]).name != "swaybg":
            continue
        image = ""
        try:
            if "-i" in args:
                idx = args.index("-i")
                if idx + 1 < len(args):
                    image = args[idx + 1]
            elif "--image" in args:
                idx = args.index("--image")
                if idx + 1 < len(args):
                    image = args[idx + 1]
        except Exception:
            image = ""
        instances.append((int(entry.name), image))
    return instances


def _wallpaper_mode() -> str:
    try:
        mode = str(config.get("wallpaper.mode", "fill")).lower()
    except Exception:
        mode = "fill"
    return mode if mode in _VALID_MODES else "fill"


def sync_swaybg_wallpaper(path: str = "") -> bool:
    """Ensures a running ``swaybg`` displays ``path``.

    Returns ``True`` when an instance is already showing that image or was
    started successfully.
    """
    if sys.platform == "win32" or not _is_wayland_session():
        return False

    if shutil.which("swaybg") is None:
        return False

    target = ""
    if path:
        try:
            candidate = Path(path)
            if candidate.exists() and candidate.is_file():
                target = str(candidate.resolve())
        except Exception:
            target = ""
    if not target:
        return False

    instances = _swaybg_instances()
    for _pid, image in instances:
        try:
            if image and Path(image).resolve() == Path(target).resolve():
                return True
        except Exception:
            continue

    # Stop the previous instance(s) so only one background surface remains.
    for pid, _image in instances:
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass

    try:
        subprocess.Popen(
            ["swaybg", "-i", target, "-m", _wallpaper_mode()],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except Exception as exc:
        logger.debug("swaybg start failed: %s", exc)
        return False


__all__ = ["sync_swaybg_wallpaper"]
