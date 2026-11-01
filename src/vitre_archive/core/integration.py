# -*- coding: utf-8 -*-
"""
Vitre Archive - Desktop & File Manager Integration Helpers
Pure Qt-free helpers and lazy-Qt desktop launchers.

File manager and desktop context menus utilize this API:
    is_archive_file(path)         -> bool
    is_archive_password_protected -> bool
    open_archive(path)            -> bool (embedded window or external process)
    quick_compress(paths, fmt)    -> Path | None
    quick_extract_here(path)      -> Path | None
    quick_extract_to_folder(path) -> Path | None
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence, Callable

from src.vitre_archive.core.models import detect_format, is_archive_path, suggest_archive_name
from src.vitre_archive.core.engine import (
    compress_to,
    extract_here,
    extract_to_folder,
    is_archive_password_protected as _check_password,
)

__all__ = [
    "detect_format",
    "is_archive_path",
    "is_archive_file",
    "is_archive_password_protected",
    "open_archive",
    "launch_manager",
    "quick_compress",
    "quick_extract_here",
    "quick_extract_to_folder",
]


def is_archive_file(path: Path | str) -> bool:
    """Checks whether the given path corresponds to a supported archive file."""
    try:
        p = Path(path)
    except Exception:
        return False
    return is_archive_path(p)


def is_archive_password_protected(path: Path | str) -> bool:
    """Checks if the archive requires password decryption."""
    return _check_password(path)


def _top_desktop():
    """Finds top-level Vitre desktop instance if running inside shell."""
    try:
        from PySide6.QtWidgets import QApplication

        for w in QApplication.topLevelWidgets():
            if hasattr(w, "launch_app"):
                return w
    except Exception:
        pass
    return None


def launch_manager(archive: Optional[Path | str] = None, as_admin: Optional[bool] = None) -> bool:
    """
    Launches Archive Manager window (embedded/toplevel first, then external process fallback).
    """
    if as_admin is None:
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin
            as_admin = bool(is_running_as_admin())
        except Exception:
            as_admin = bool(os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

    arg = f" '{Path(archive)}'" if archive else ""

    # 1) Top-level Vitre shell window
    try:
        desk = _top_desktop()
        if desk is not None and hasattr(desk, "launch_app"):
            if desk.launch_app(f"vitre-archive{arg}", as_admin=as_admin):
                return True
    except Exception:
        pass

    # 2) Apps manager launcher service
    try:
        from src.vitre_shell.services.apps_manager import apps_manager

        if apps_manager.launch(f"vitre-archive{arg}", as_admin=as_admin):
            return True
    except Exception:
        pass

    # 3) External process fallback
    try:
        cmd = [sys.executable, "-m", "src.vitre_archive.main"]
        if as_admin:
            cmd.append("--as-admin")
        if archive:
            cmd.append(str(Path(archive)))
        env = dict(os.environ)
        if as_admin:
            env["VITRE_ADMIN"] = "1"
            env["ARTAN_ADMIN"] = "1"
        subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=(sys.platform != "win32"),
        )
        return True
    except Exception:
        return False


def open_archive(path: Path | str, as_admin: Optional[bool] = None) -> bool:
    """Opens target archive with Archive Manager."""
    return launch_manager(path, as_admin=as_admin)


def _parent_for(paths: Sequence[Path | str]) -> Path:
    first = Path(str(paths[0]))
    return first.parent if first.is_file() else first.parent


def quick_compress(
    paths: Sequence[Path | str],
    fmt: str = "zip",
    dest: Optional[Path | str] = None,
    password: Optional[str] = None,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> Optional[Path]:
    """
    Quickly compresses selected files; writes to parent directory if destination is not specified.
    """
    srcs = [Path(str(p)) for p in paths if Path(str(p)).exists()]
    if not srcs:
        return None
    if dest is None:
        dest = _parent_for(srcs) / suggest_archive_name(srcs, fmt)
    return compress_to(dest, srcs, fmt=fmt, password=password, progress=progress)


def quick_extract_here(
    archive: Path | str,
    password: Optional[str] = None,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> Optional[Path]:
    """Extracts archive directly in its current parent directory."""
    return extract_here(archive, password=password, progress=progress)


def quick_extract_to_folder(
    archive: Path | str,
    password: Optional[str] = None,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> Optional[Path]:
    """Extracts archive into a newly created subfolder bearing the archive's stem name."""
    return extract_to_folder(archive, password=password, progress=progress)

