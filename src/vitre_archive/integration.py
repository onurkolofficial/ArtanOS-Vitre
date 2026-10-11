# -*- coding: utf-8 -*-
"""
Vitre Archive - Desktop / File Manager Integration Helpers
Qt içermeyen saf yardımcılar + tembel Qt kullanan başlatıcılar.

Dosya yöneticisi ve masaüstü bağlam menüleri buradaki API'yi kullanır:
    is_archive_file(path)      -> bool
    open_archive(path)         -> bool (gömülü pencere ya da harici süreç)
    quick_compress(paths, fmt) -> Path | None
    quick_extract_here(path)   -> Path | None
    quick_extract_to_folder(path) -> Path | None
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

from .models import detect_format, is_archive_path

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
    try:
        p = Path(path)
    except Exception:
        return False
    return is_archive_path(p)


def is_archive_password_protected(path: Path | str) -> bool:
    from .engine import is_archive_password_protected as _check
    return _check(path)



def _top_desktop():
    try:
        from PySide6.QtWidgets import QApplication

        for w in QApplication.topLevelWidgets():
            if hasattr(w, "open_embedded_app"):
                return w
    except Exception:
        pass
    return None


def launch_manager(archive: Optional[Path | str] = None) -> bool:
    """Arşiv Yöneticisi penceresini açar (önce gömülü, sonra harici)."""
    arg = f" '{Path(archive)}'" if archive else ""
    # 1) Gömülü QVitre penceresi
    try:
        desk = _top_desktop()
        if desk is not None and hasattr(desk, "open_embedded_app"):
            if desk.open_embedded_app(f"vitre-archive{arg}"):
                return True
    except Exception:
        pass
    # 2) apps_manager
    try:
        from src.vitre_shell.services.apps_manager import apps_manager

        if apps_manager.launch(f"vitre-archive{arg}"):
            return True
    except Exception:
        pass
    # 3) Harici süreç
    try:
        cmd = [sys.executable, "-m", "src.vitre_archive.main"]
        if archive:
            cmd.append(str(Path(archive)))
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=(sys.platform != "win32"))
        return True
    except Exception:
        return False


def open_archive(path: Path | str) -> bool:
    return launch_manager(path)


def _parent_for(paths: Sequence[Path | str]) -> Path:
    first = Path(str(paths[0]))
    return first.parent if first.is_file() else first.parent


def quick_compress(paths: Sequence[Path | str], fmt: str = "zip",
                   dest: Optional[Path | str] = None,
                   password: Optional[str] = None,
                   progress: Optional[Callable[[int, int, str], None]] = None) -> Optional[Path]:
    """Seçili dosyaları hızlıca sıkıştırır; hedef verilmezse kaynak klasöre yazar."""
    from .engine import compress_to
    from .models import suggest_archive_name

    srcs = [Path(str(p)) for p in paths if Path(str(p)).exists()]
    if not srcs:
        return None
    if dest is None:
        dest = _parent_for(srcs) / suggest_archive_name(srcs, fmt)
    return compress_to(dest, srcs, fmt=fmt, password=password, progress=progress)


def quick_extract_here(archive: Path | str,
                       password: Optional[str] = None,
                       progress: Optional[Callable[[int, int, str], None]] = None) -> Optional[Path]:
    from .engine import extract_here

    return extract_here(archive, password=password, progress=progress)


def quick_extract_to_folder(archive: Path | str,
                            password: Optional[str] = None,
                            progress: Optional[Callable[[int, int, str], None]] = None) -> Optional[Path]:
    from .engine import extract_to_folder

    return extract_to_folder(archive, password=password, progress=progress)
