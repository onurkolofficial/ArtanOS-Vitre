# -*- coding: utf-8 -*-
"""
Vitre UI - Universal Unicode Font Helper (src/vitre_ui/core/font_helper.py)
Ensures system-wide font fallback coverage for complex scripts:
Korean (Hangul), Hindi (Devanagari), Thai, Chinese (Simplified/Traditional),
Japanese, Arabic, Persian, Cyrillic, and European Latin extensions.
Eliminates tofu boxes ([][][]) across all controls, dropdowns, and surfaces.
"""

import os
import sys
from pathlib import Path
from typing import List, Optional
from PySide6.QtGui import QFont, QFontDatabase


UNIVERSAL_UNICODE_FONT_FAMILIES: List[str] = [
    "Inter",
    "Segoe UI",
    # Korean (Hangul)
    "Malgun Gothic",
    "NanumGothic",
    "Nanum Myeongjo",
    "Noto Sans CJK KR",
    "Noto Sans KR",
    "Batang",
    "Gulim",
    # Hindi (Devanagari)
    "Nirmala UI",
    "Noto Sans Devanagari",
    "Lohit Devanagari",
    "Gargi",
    "Mangal",
    "Utsaah",
    "Samyak Devanagari",
    "Nakula",
    "Sahadeva",
    # Thai
    "Leelawadee UI",
    "Leelawadee",
    "Noto Sans Thai",
    "Loma",
    "Garuda",
    "Norasi",
    "Kinnari",
    "Waree",
    "Tahoma",
    # Chinese (Simplified & Traditional)
    "Microsoft YaHei",
    "SimSun",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    # Japanese
    "Meiryo",
    "Yu Gothic",
    "MS Gothic",
    "Noto Sans CJK JP",
    # Arabic & Persian
    "Segoe UI",
    "Tahoma",
    "Noto Sans Arabic",
    # Latin / Sans Fallbacks
    "Ubuntu",
    "DejaVu Sans",
    "Arial",
    "sans-serif",
]

_FONTS_LOADED: bool = False


def load_unicode_fallback_fonts() -> None:
    """
    Registers platform-specific fonts for non-Latin scripts (Korean, Hindi, Thai, etc.)
    into QFontDatabase dynamically from standard OS directories.
    Handles case-insensitive matches, collection files (.ttc), and recursive search.
    Runs idempotently (only scans and registers once per process).
    """
    global _FONTS_LOADED
    if _FONTS_LOADED:
        return
    _FONTS_LOADED = True

    registered_paths = set()

    # 1. Windows / WSL Fonts Directory
    win_font_dirs = []
    windir = os.environ.get("WINDIR") or os.environ.get("SYSTEMROOT")
    if windir:
        win_font_dirs.append(Path(windir) / "Fonts")
    for wsl_cand in ("/mnt/c/Windows/Fonts", "/mnt/c/WINDOWS/Fonts", "/mnt/c/windows/fonts", "/c/Windows/Fonts"):
        p = Path(wsl_cand)
        if p.is_dir():
            win_font_dirs.append(p)

    target_win_keywords = (
        "malgun", "gulim", "batang", "nanum",
        "nirmala", "mangal", "utsaah", "lohit", "gargi", "samyak",
        "leelaw", "tahoma", "garuda", "loma", "tlwg",
        "msyh", "meiryo", "yu gothic", "cjk"
    )

    for w_fonts in win_font_dirs:
        try:
            if w_fonts.is_dir():
                for f in w_fonts.iterdir():
                    if not f.is_file():
                        continue
                    fname_lower = f.name.lower()
                    if fname_lower.endswith((".ttf", ".ttc", ".otf")):
                        if any(k in fname_lower for k in target_win_keywords):
                            fp_str = str(f)
                            if fp_str not in registered_paths:
                                try:
                                    font_id = QFontDatabase.addApplicationFont(fp_str)
                                    if font_id >= 0:
                                        registered_paths.add(fp_str)
                                except Exception:
                                    pass
        except Exception:
            pass

    # 2. Linux / Debian / ArtanOS Standard Font Directories (Recursive scan)
    scan_dirs = [
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path(os.path.expanduser("~/.local/share/fonts")),
        Path(os.path.expanduser("~/.fonts")),
    ]
    target_linux_keywords = (
        "tlwg", "thai", "loma", "garuda", "norasi", "kinnari", "waree",
        "deva", "hindi", "lohit", "gargi", "samyak", "nakula", "sahadeva", "nirmala",
        "nanum", "noto", "cjk", "kr", "hangul", "korean", "malgun",
    )

    for base_d in scan_dirs:
        try:
            if base_d.is_dir():
                for f in base_d.rglob("*"):
                    if not f.is_file():
                        continue
                    fname_lower = f.name.lower()
                    if fname_lower.endswith((".ttf", ".ttc", ".otf")):
                        full_path_lower = str(f).lower()
                        if any(k in fname_lower or k in full_path_lower for k in target_linux_keywords):
                            fp_str = str(f)
                            if fp_str not in registered_paths:
                                try:
                                    font_id = QFontDatabase.addApplicationFont(fp_str)
                                    if font_id >= 0:
                                        registered_paths.add(fp_str)
                                except Exception:
                                    pass
        except Exception:
            pass


def ensure_unicode_font_support(font: Optional[QFont] = None) -> QFont:
    """
    Guarantees Unicode fallback fonts are loaded and attaches the universal
    font family stack to the provided QFont (or creates a new QFont).
    """
    load_unicode_fallback_fonts()
    if font is None:
        font = QFont()
    font.setFamilies(UNIVERSAL_UNICODE_FONT_FAMILIES)
    return font


def apply_unicode_font_families(font: QFont) -> QFont:
    """
    In-place attaches the universal Unicode font families stack to an existing QFont.
    """
    load_unicode_fallback_fonts()
    font.setFamilies(UNIVERSAL_UNICODE_FONT_FAMILIES)
    return font
