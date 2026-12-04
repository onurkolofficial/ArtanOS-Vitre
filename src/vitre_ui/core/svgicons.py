"""
QArtanOS SvgIconHelper & Universal Icon Engine
Pixel-crisp vector icons, rich Emoji rendering, and image/pixmap loading.
"""

import os
from pathlib import Path
from typing import Union, Optional, List, Dict, Tuple
from PySide6.QtGui import QPixmap, QIcon, QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QPolygonF
from PySide6.QtCore import Qt, QPointF, QRectF

try:
    from PySide6.QtSvg import QSvgRenderer
    HAS_SVG = True
except ImportError:
    HAS_SVG = False


def _is_cursor_theme(theme_dir: Path) -> bool:
    """Returns True if the theme directory is a cursor theme (has cursors/ subdir)."""
    try:
        return (theme_dir / "cursors").is_dir()
    except Exception:
        return False


def get_installed_system_icon_themes() -> List[Dict[str, str]]:
    """
    Scans standard Linux XDG icon theme directories (/usr/share/icons, ~/.local/share/icons, etc.)
    and returns a list of installed system icon themes.
    """
    themes = []
    seen = set()
    search_dirs = [
        Path("/usr/share/icons"),
        Path("/usr/local/share/icons"),
        Path.home() / ".local/share/icons",
        Path.home() / ".icons",
    ]
    try:
        for p in QIcon.themeSearchPaths():
            if p and not p.startswith(":"):
                search_dirs.append(Path(p))
    except Exception:
        pass

    for base in search_dirs:
        if not base.exists() or not base.is_dir():
            continue
        try:
            current_search = list(QIcon.themeSearchPaths())
            base_str = str(base)
            if base_str not in current_search:
                current_search.append(base_str)
            QIcon.setThemeSearchPaths(current_search)
        except Exception:
            pass
        try:
            for sub in sorted(base.iterdir(), key=lambda x: x.name.lower()):
                if not sub.is_dir() or sub.name in seen or sub.name.startswith("."):
                    continue
                theme_file = sub / "index.theme"
                if theme_file.exists() and theme_file.is_file():
                    # Skip cursor themes (they have a cursors/ subdirectory)
                    if _is_cursor_theme(sub):
                        continue
                    seen.add(sub.name)
                    name = sub.name
                    comment = ""
                    try:
                        with open(theme_file, "r", encoding="utf-8", errors="ignore") as f:
                            for line in f:
                                if line.startswith("Name="):
                                    name = line.replace("Name=", "").strip()
                                elif line.startswith("Comment=") and not comment:
                                    comment = line.replace("Comment=", "").strip()
                    except Exception:
                        pass
                    clean_name = name.replace(" (Sistem)", "").replace(" (System)", "").strip()
                    themes.append({
                        "id": f"system:{sub.name}",
                        "name": f"{clean_name} (System)",
                        "clean_name": clean_name,
                        "raw_id": sub.name,
                        "comment": comment or f"System icon theme: {clean_name}",
                        "path": str(sub)
                    })
        except Exception:
            pass

    # Standard fallback mock themes if running outside Linux desktop
    if not themes:
        themes = [
            {"id": "system:Adwaita", "name": "Adwaita (System)", "clean_name": "Adwaita", "raw_id": "Adwaita", "comment": "Standard Freedesktop / GNOME icon theme", "path": "/usr/share/icons/Adwaita"},
            {"id": "system:Papirus", "name": "Papirus (System)", "clean_name": "Papirus", "raw_id": "Papirus", "comment": "Modern Material icon theme", "path": "/usr/share/icons/Papirus"},
            {"id": "system:Breeze", "name": "Breeze (System)", "clean_name": "Breeze", "raw_id": "Breeze", "comment": "Elegant KDE Plasma icon theme", "path": "/usr/share/icons/Breeze"},
        ]
    return themes


def hex_to_rgba(hex_str: str, alpha: float = 1.0) -> str:
    """Converts a hex color string (#rgb, #rrggbb) to standard CSS rgba(r, g, b, a)."""
    h = str(hex_str).lstrip("#").strip()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) >= 6:
        try:
            r = int(h[0:2], 16)
            g = int(h[2:4], 16)
            b = int(h[4:6], 16)
            return f"rgba({r}, {g}, {b}, {alpha})"
        except ValueError:
            pass
    return f"rgba(56, 189, 248, {alpha})"


def get_icon_for_file(path_or_name: Union[Path, str]) -> str:
    """
    Returns appropriate theme icon name for a given file path or filename.
    Correctly inspects desktop files for custom icons, and maps extensions to
    distinct, recognizable vector document types (PDF, Word, Excel, Slide, Code, Text, Blank).
    """
    p = Path(path_or_name)
    if p.is_dir() or str(path_or_name).endswith(("/", "\\")):
        return "folder"
    ext = p.suffix.lower()

    if ext == ".desktop":
        try:
            if p.exists() and p.is_file():
                content = p.read_text(encoding="utf-8", errors="ignore")
                for line in content.splitlines():
                    line = line.strip()
                    if line.startswith("Icon="):
                        ic = line.split("=", 1)[1].strip()
                        if ic:
                            return ic
        except Exception:
            pass
        stem_lower = p.stem.lower()
        if "terminal" in stem_lower:
            return "terminal"
        elif "store" in stem_lower:
            return "store"
        elif "setting" in stem_lower:
            return "settings"
        elif "file" in stem_lower:
            return "folder"
        return "app"

    # Specific file extension mappings
    ext_map = {
        # Documents
        ".pdf": "file_pdf",
        ".doc": "file_doc", ".docx": "file_doc", ".odt": "file_doc", ".rtf": "file_doc",
        ".xls": "file_sheet", ".xlsx": "file_sheet", ".ods": "file_sheet", ".csv": "file_sheet",
        ".ppt": "file_slide", ".pptx": "file_slide", ".odp": "file_slide",
        # Source Code & Scripts
        ".py": "file_code", ".sh": "file_code", ".bash": "file_code", ".zsh": "file_code",
        ".js": "file_code", ".ts": "file_code", ".jsx": "file_code", ".tsx": "file_code",
        ".html": "file_code", ".htm": "file_code", ".css": "file_code", ".scss": "file_code",
        ".json": "file_code", ".xml": "file_code", ".c": "file_code", ".cpp": "file_code",
        ".h": "file_code", ".hpp": "file_code", ".rs": "file_code", ".go": "file_code",
        ".java": "file_code", ".kt": "file_code", ".swift": "file_code", ".lua": "file_code",
        ".sql": "file_code", ".php": "file_code",
        # Plain Text & Config
        ".txt": "file_text", ".md": "file_text", ".log": "file_text", ".ini": "file_text",
        ".conf": "file_text", ".cfg": "file_text", ".yaml": "file_text", ".yml": "file_text",
        ".toml": "file_text",
        # Media & Packages
        ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
        ".svg": "image", ".bmp": "image", ".gif": "image", ".ico": "image",
        ".mp4": "video", ".mkv": "video", ".webm": "video", ".avi": "video",
        ".mov": "video", ".flv": "video",
        ".mp3": "volume_high", ".wav": "volume_high", ".ogg": "volume_high",
        ".flac": "volume_high", ".m4a": "volume_high", ".aac": "volume_high",
        ".zip": "package", ".tar": "package", ".gz": "package", ".xz": "package",
        ".bz2": "package", ".7z": "package", ".rar": "package", ".deb": "package",
        ".rpm": "package", ".iso": "package",
        # Plain / blank files (düz dosyalar için boş görünüm)
        ".bin": "file_plain", ".dat": "file_plain", ".raw": "file_plain",
        ".bak": "file_plain", ".tmp": "file_plain", "": "file_plain",
    }
    return ext_map.get(ext, "file_plain")


class SvgIconHelper:
    """
    Universal icon provider for ArtanOS.
    Renders pixel-crisp vector SVGs, high-resolution emojis, and image files.
    """

    SVGS = {
        "artan": '<svg viewBox="0 0 24 24"><polygon points="8.623,6.247 2.849,13.507 2.849,22 12,10.493" fill="{fill}"/><polygon points="8.623,6.247 2.849,13.507 2.849,22 12,10.493" fill="#000000" fill-opacity="0.37"/><polygon points="7.983,7.052 9.4,5.27 12.8,9.54 11.36,11.299" fill="#000000" fill-opacity="0.30"/><polygon points="12,2 21.151,13.507 21.151,22 12,10.493 8.623,6.247" fill="{fill}"/></svg>',
        "vitre": '<svg viewBox="0 0 24 24"><polygon points="8.623,6.247 2.849,13.507 2.849,22 12,10.493" fill="{fill}"/><polygon points="8.623,6.247 2.849,13.507 2.849,22 12,10.493" fill="#000000" fill-opacity="0.37"/><polygon points="7.983,7.052 9.4,5.27 12.8,9.54 11.36,11.299" fill="#000000" fill-opacity="0.30"/><polygon points="12,2 21.151,13.507 21.151,22 12,10.493 8.623,6.247" fill="{fill}"/></svg>',
        "home": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9.5 22V14.5a2.5 2.5 0 0 1 5 0V22"/></svg>',
        "network": '<svg viewBox="0 0 24 24"><rect width="6" height="6" x="2" y="2" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="6" height="6" x="16" y="2" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="6" height="6" x="9" y="16" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M5 8v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8M12 13v3"/></svg>',
        "ethernet": '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 10v4M12 10v4M16 10v4" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M9 19v2h6v-2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "ethernet_off": '<svg viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 10v4M12 10v4M16 10v4" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "chevron_up": '<svg viewBox="0 0 24 24"><polyline points="18 15 12 9 6 15" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevron_down": '<svg viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevron_left": '<svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevron_right": '<svg viewBox="0 0 24 24"><polyline points="9 18 15 12 9 6" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow_left": '<svg viewBox="0 0 24 24"><line x1="19" y1="12" x2="5" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="12 19 5 12 12 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow_right": '<svg viewBox="0 0 24 24"><line x1="5" y1="12" x2="19" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="12 5 19 12 12 19" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow_up": '<svg viewBox="0 0 24 24"><line x1="12" y1="19" x2="12" y2="5" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="5 12 12 5 19 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow_down": '<svg viewBox="0 0 24 24"><line x1="12" y1="5" x2="12" y2="19" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="19 12 12 19 5 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "bell": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M13.73 21a2 2 0 0 1-3.46 0"></path></svg>',
        "wifi": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M1.42 9a16 16 0 0 1 21.16 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_off": '<svg viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M16.72 11.06A10.94 10.94 0 0 1 19.08 12.55M5 12.55a10.94 10.94 0 0 1 5.17-2.39M10.71 5.05A16 16 0 0 1 22.58 9M1.42 9a15.91 15.91 0 0 1 4.7-2.88M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_low": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_medium": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_high": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M1.42 9a16 16 0 0 1 21.16 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "bluetooth": '<svg viewBox="0 0 24 24"><polyline points="6.5 6.5 17.5 17.5 12 23 12 1 17.5 6.5 6.5 17.5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "bluetooth_off": '<svg viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="6.5 6.5 17.5 17.5 12 23 12 1 17.5 6.5 6.5 17.5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "volume_high": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19.07 4.93a10 10 0 0 1 0 14.14M17.3 6.7a7.5 7.5 0 0 1 0 10.6M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_medium": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_low": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_mute": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><line x1="23" y1="9" x2="17" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><line x1="17" y1="9" x2="23" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "battery": '<svg viewBox="0 0 24 24"><rect x="2" y="6" width="16" height="12" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"></rect><line x1="21" y1="10" x2="21" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "power": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M18.36 6.64a9 9 0 1 1-12.73 0"></path><line x1="12" y1="2" x2="12" y2="12" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"></line></svg>',
        "airplane": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.3c.4-.2.6-.6.5-1.1z"/></svg>',
        "moon": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
        "sun": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
        "leaf": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>',
        "dark_mode": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="{fill}" d="M12 3a9 9 0 0 0 0 18V3z"/></svg>',
        "hotspot": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0"/><circle cx="12" cy="18" r="2" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/></svg>',
        "screen_mirror": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="21" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="17" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "display": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="21" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="17" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "storage": '<svg viewBox="0 0 24 24"><rect x="2.5" y="4" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="7.25" r="1.1" fill="{stroke}"/><line x1="10" y1="7.25" x2="17.5" y2="7.25" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/><rect x="2.5" y="13.5" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="16.75" r="1.1" fill="{stroke}"/><line x1="10" y1="16.75" x2="17.5" y2="16.75" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/></svg>',
        "harddrive": '<svg viewBox="0 0 24 24"><rect x="2.5" y="4" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="7.25" r="1.1" fill="{stroke}"/><line x1="10" y1="7.25" x2="17.5" y2="7.25" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/><rect x="2.5" y="13.5" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="16.75" r="1.1" fill="{stroke}"/><line x1="10" y1="16.75" x2="17.5" y2="16.75" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/></svg>',
        "pie_chart": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 12A10 10 0 0 0 12 2v10z"/></svg>',
        "disc": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "usb": '<svg viewBox="0 0 24 24"><circle cx="10" cy="7" r="1" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="4" cy="20" r="2" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M4.7 19.3 19 5M21 3l-3 1 2 2zM9.26 7.68 5 12l2 5M10 14l5 2 3.5-3.5"/><rect width="2" height="2" x="18" y="10" rx="0.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/></svg>',
        "burn": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 3z"/></svg>',
        "partition": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="5" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="9" x2="9" y1="5" y2="19" stroke="{stroke}" stroke-width="2"/><line x1="16" x2="16" y1="5" y2="19" stroke="{stroke}" stroke-width="2"/></svg>',
        "windows": '<svg viewBox="0 0 24 24"><path fill="{fill}" d="M3 5.555L10.457 4.5v6.953H3V5.555zm0 12.89L10.457 19.5v-6.953H3v5.898zM11.543 4.344L21 3v8.453h-9.457V4.344zm9.457 8.203V21l-9.457-1.344v-7.109H21z"/></svg>',
        "linux": '<svg viewBox="0 0 24 24"><path fill="{fill}" d="M12 2a4 4 0 0 0-4 4c0 1.2.5 2.3 1.3 3.1A6 6 0 0 0 6 15c0 1.7.9 3.2 2.2 4.1C7.4 20 6.8 21 6.8 22h10.4c0-1-.6-2-1.4-2.9 1.3-.9 2.2-2.4 2.2-4.1 0-2.8-1.9-5.2-4.5-5.8.8-.8 1.3-1.9 1.3-3.2a4 4 0 0 0-4-4z"/><circle cx="10.5" cy="5.5" r=".75" fill="#ffffff"/><circle cx="13.5" cy="5.5" r=".75" fill="#ffffff"/><path d="M11 7h2l-1 1.5z" fill="#f59e0b"/></svg>',
        "record": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
        "screenshot": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "camera-video": '<svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><polygon points="16 10 21 6.5 21 17.5 16 14" fill="{fill}" fill-opacity="0.85" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9.5" cy="12" r="2.6" fill="#ef4444" stroke="#ffffff" stroke-width="1.2"/></svg>',
        "camera": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3" fill="{fill}" fill-opacity="0.75" stroke="{stroke}" stroke-width="1.8"/></svg>',
        "screencast": '<svg viewBox="0 0 24 24"><rect width="18" height="13" x="3" y="3" rx="2" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="20" y2="20" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="16" y2="20" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="9.5" r="3" fill="#ef4444" stroke="#ffffff" stroke-width="1.2"/></svg>',
        "folder_plus": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/><line x1="12" y1="11" x2="12" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="14" x2="15" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "file_plus": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="18" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="15" x2="15" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "store": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 10a4 4 0 0 1-8 0"/></svg>',
        "settings": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "image": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="3" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="1.8"/><circle cx="8.5" cy="8.5" r="2" fill="{fill}"/><path fill="{fill}" fill-opacity="0.6" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" d="m21 15-4.5-4.5a2 2 0 0 0-2.8 0L5 19.5"/></svg>',
        "terminal": '<svg viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="18" rx="3" fill="#05101a" stroke="{stroke}" stroke-width="1.8"/><polyline points="6 12 10 9 6 6" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="13" x2="17" y2="13" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "folder": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M2 6a2 2 0 0 1 2-2h4.5l2 2H20a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6z"/><path fill="{fill}" fill-opacity="0.45" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" d="M2 10h20v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-8z"/></svg>',
        "file_pdf": '<svg viewBox="0 0 24 24"><path fill="#ef4444" fill-opacity="0.12" stroke="#ef4444" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#ef4444" fill-opacity="0.25" stroke="#ef4444" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#ef4444"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">PDF</text></svg>',
        "file_doc": '<svg viewBox="0 0 24 24"><path fill="#2563eb" fill-opacity="0.12" stroke="#2563eb" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#2563eb" fill-opacity="0.25" stroke="#2563eb" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#2563eb"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">DOC</text></svg>',
        "file_sheet": '<svg viewBox="0 0 24 24"><path fill="#10b981" fill-opacity="0.12" stroke="#10b981" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#10b981" fill-opacity="0.25" stroke="#10b981" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#10b981"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">XLS</text></svg>',
        "file_slide": '<svg viewBox="0 0 24 24"><path fill="#f97316" fill-opacity="0.12" stroke="#f97316" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#f97316" fill-opacity="0.25" stroke="#f97316" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#f97316"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">PPT</text></svg>',
        "file_code": '<svg viewBox="0 0 24 24"><path fill="#8b5cf6" fill-opacity="0.12" stroke="#8b5cf6" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#8b5cf6" fill-opacity="0.25" stroke="#8b5cf6" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#8b5cf6"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">&lt;/&gt;</text></svg>',
        "file_text": '<svg viewBox="0 0 24 24"><path fill="#334155" fill-opacity="0.12" stroke="#334155" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#334155" fill-opacity="0.25" stroke="#334155" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#334155"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle" letter-spacing="0.5">TXT</text></svg>',
        "documents": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="16" y1="13" x2="8" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="17" x2="8" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="9" x2="8" y2="9" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "document": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="16" y1="13" x2="8" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="17" x2="8" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="9" x2="8" y2="9" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "quickstart": '<svg viewBox="0 0 24 24"><polygon points="12,2 15,9 22,12 15,15 12,22 9,15 2,12 9,9" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="3" fill="{fill}"/></svg>',
        "help": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="17" r="1" fill="{stroke}"/></svg>',
        "rocket": '<svg viewBox="0 0 24 24"><path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z" fill="{fill}" stroke="{stroke}" stroke-width="2"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2"/><circle cx="15" cy="9" r="1.5" fill="{stroke}"/></svg>',
        "keyboard": '<svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2"/><line x1="6" y1="8" x2="6.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="8" x2="10.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="8" x2="14.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="8" x2="18.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="6" y1="12" x2="6.01" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="12" x2="18.01" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="7" y1="16" x2="17" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "sysman": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="7.5 12.5 10 10 12 12 14.5 9.5 16.5 11.5" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="7.5" y1="15.5" x2="16.5" y2="15.5" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><circle cx="10" cy="10" r="1.1" fill="{stroke}"/><circle cx="14.5" cy="9.5" r="1.1" fill="{stroke}"/></svg>',
        "file_plain": '<svg viewBox="0 0 24 24"><path fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#94a3b8" fill-opacity="0.15" stroke="#94a3b8" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "palette": '<svg viewBox="0 0 24 24"><circle cx="13.5" cy="6.5" r=".5" fill="{fill}"/><circle cx="17.5" cy="10.5" r=".5" fill="{fill}"/><circle cx="8.5" cy="7.5" r=".5" fill="{fill}"/><circle cx="6.5" cy="12.5" r=".5" fill="{fill}"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.563-2.512 5.563-5.563C22 6.5 17.5 2 12 2Z"/></svg>',
        "layout": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="3" y1="15" x2="21" y2="15" stroke="{stroke}" stroke-width="2"/></svg>',
        "sliders": '<svg viewBox="0 0 24 24"><line x1="4" y1="21" x2="4" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="10" x2="4" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="21" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="8" x2="12" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="20" y1="21" x2="20" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="20" y1="12" x2="20" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="1" y1="14" x2="7" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="8" x2="15" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="17" y1="16" x2="23" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "language": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="12" x2="22" y2="12" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
        "time": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.2" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="4.2" x2="12" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="19.8" y1="12" x2="18" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="19.8" x2="12" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4.2" y1="12" x2="6" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M12 7.5V12l3.5 2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="1.6" fill="{stroke}"/></svg>',
        "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.2" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="4.2" x2="12" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="19.8" y1="12" x2="18" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="19.8" x2="12" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4.2" y1="12" x2="6" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M12 7.5V12l3.5 2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="1.6" fill="{stroke}"/></svg>',
        "history": '<svg viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="3 3 3 8 8 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="12 7 12 12 15 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "alarm": '<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><polyline points="12 9 12 13 15 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="m5 3-2 2M19 3l2 2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "timer": '<svg viewBox="0 0 24 24"><line x1="10" x2="14" y1="2" y2="2" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" x2="12" y1="14" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="14" r="8" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "stopwatch": '<svg viewBox="0 0 24 24"><circle cx="12" cy="14" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="2" x2="12" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="14" x2="15" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "flag": '<svg viewBox="0 0 24 24"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="4" x2="4" y1="22" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "info": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="16" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="8" r="1" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
        "search": '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="21" y1="21" x2="16.65" y2="16.65" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "play": '<svg viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "pause": '<svg viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16" rx="1" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/><rect x="14" y="4" width="4" height="16" rx="1" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/></svg>',
        "stop": '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/></svg>',
        "backward": '<svg viewBox="0 0 24 24"><polyline points="11 17 6 12 11 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="18 17 13 12 18 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "forward": '<svg viewBox="0 0 24 24"><polyline points="13 17 18 12 13 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="6 17 11 12 6 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevrons_left": '<svg viewBox="0 0 24 24"><polyline points="11 17 6 12 11 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="18 17 13 12 18 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevrons_right": '<svg viewBox="0 0 24 24"><polyline points="13 17 18 12 13 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="6 17 11 12 6 7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "skip_back": '<svg viewBox="0 0 24 24"><polygon points="19 20 9 12 19 4 19 20" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="5" y1="19" x2="5" y2="5" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "skip_forward": '<svg viewBox="0 0 24 24"><polygon points="5 4 15 12 5 20 5 4" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="19" y1="5" x2="19" y2="19" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "repeat": '<svg viewBox="0 0 24 24"><polyline points="17 1 21 5 17 9" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>',
        "trash": '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="11" x2="14" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "lock": '<svg viewBox="0 0 24 24"><rect width="18" height="11" x="3" y="11" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
        "shield": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4"/></svg>',
        "shield_key": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><circle cx="12" cy="14" r="2" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M12 16v2"/></svg>',
        "log_out": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="21" y1="12" x2="9" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "refresh": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>',
        "window_minimize": '<svg viewBox="0 0 24 24"><line x1="5" y1="14" x2="19" y2="14" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "window_maximize": '<svg viewBox="0 0 24 24"><rect width="14" height="14" x="5" y="5" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "window_restore": '<svg viewBox="0 0 24 24"><rect width="10" height="10" x="9" y="5" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 9v10a1.5 1.5 0 0 0 1.5 1.5H15"/></svg>',
        "window_close": '<svg viewBox="0 0 24 24"><line x1="6.5" y1="6.5" x2="17.5" y2="17.5" stroke="{stroke}" stroke-width="2.3" stroke-linecap="round"/><line x1="17.5" y1="6.5" x2="6.5" y2="17.5" stroke="{stroke}" stroke-width="2.3" stroke-linecap="round"/></svg>',
        
        # New SVGs for Terminal & Universal controls
        "split_horizontal": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="3" x2="12" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "split_vertical": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="3" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2"/></svg>',
        "plus": '<svg viewBox="0 0 24 24"><line x1="12" y1="5" x2="12" y2="19" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/><line x1="5" y1="12" x2="19" y2="12" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/></svg>',
        "copy": '<svg viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "paste": '<svg viewBox="0 0 24 24"><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><rect x="8" y="2" width="8" height="4" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "link": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>',
        "unlink": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m18.84 12.25 1.72-1.71a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m5.16 11.75-1.72 1.71a5 5 0 0 0 7.07 7.07l1.71-1.71"/><line x1="2" y1="2" x2="22" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "pin": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 3h6v6l3 5H6l3-5z"/><line x1="12" y1="14" x2="12" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="21" r="1" fill="{stroke}"/></svg>',
        "zap": '<svg viewBox="0 0 24 24"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "font": '<svg viewBox="0 0 24 24"><polyline points="4 7 4 4 20 4 20 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="4" x2="12" y2="20" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="20" x2="15" y2="20" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "notepad": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="9" y1="13" x2="15" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="17" x2="13" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "calculator": '<svg viewBox="0 0 24 24"><rect width="16" height="20" x="4" y="2" rx="3" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2"/><line x1="8" x2="16" y1="6" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" x2="16" y1="14" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M8 10h.01M12 10h.01M16 10h.01M8 14h.01M12 14h.01M8 18h.01M12 18h.01"/></svg>',
        "bold": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" d="M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/><path fill="none" stroke="{stroke}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" d="M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z"/></svg>',
        "italic": '<svg viewBox="0 0 24 24"><line x1="19" y1="4" x2="10" y2="4" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="14" y1="20" x2="5" y2="20" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="15" y1="4" x2="9" y2="20" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "underline": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M6 3v7a6 6 0 0 0 12 0V3"/><line x1="4" y1="21" x2="20" y2="21" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "strikethrough": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M16 4H9a3 3 0 0 0-2.83 4M6 16a4 4 0 0 0 4 4h6a3 3 0 0 0 3-3c0-2-1.5-2.5-4-3"/><line x1="4" y1="12" x2="20" y2="12" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "text_color": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m6 16 6-13 6 13"/><line x1="8" y1="12" x2="16" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="20.5" x2="20" y2="20.5" stroke="{stroke}" stroke-width="2.8" stroke-linecap="round"/></svg>',
        "highlighter": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m14 4 6 6-9 9H5v-6l9-9z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m11 7 6 6"/><line x1="3" y1="21" x2="9" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "clear_format": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M4 6V4h14v2"/><line x1="11" y1="4" x2="11" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="15" x2="21" y2="20" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="15" x2="16" y2="20" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_left": '<svg viewBox="0 0 24 24"><line x1="17" y1="10" x2="3" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="17" y1="18" x2="3" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_center": '<svg viewBox="0 0 24 24"><line x1="18" y1="10" x2="6" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="18" x2="6" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_right": '<svg viewBox="0 0 24 24"><line x1="21" y1="10" x2="7" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="18" x2="7" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_justify": '<svg viewBox="0 0 24 24"><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="10" x2="3" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="18" x2="3" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "list_bullet": '<svg viewBox="0 0 24 24"><line x1="8" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="3.5" cy="6" r="1.5" fill="{stroke}"/><circle cx="3.5" cy="12" r="1.5" fill="{stroke}"/><circle cx="3.5" cy="18" r="1.5" fill="{stroke}"/></svg>',
        "list_number": '<svg viewBox="0 0 24 24"><line x1="10" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" d="M3 5v3M2.5 6.5 3 5"/><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" d="M2.5 11.5a1.5 1.5 0 0 1 2.5.5c0 1-2 2-2 2h2"/><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" d="M2.5 16.5h2a1 1 0 0 1 0 2h-1a1 1 0 0 1 1 2h-2"/></svg>',
        "word_wrap": '<svg viewBox="0 0 24 24"><line x1="3" y1="6" x2="17" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="11" x2="13" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3 16h11a3 3 0 0 1 3 3 3 3 0 0 1-3 3H7"/><polyline points="6 14 3 16 6 18" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "markdown": '<svg viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="18" rx="3.5" fill="none" stroke="{stroke}" stroke-width="1.8"/><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M6 15V9l3 3 3-3v6"/><line x1="17" y1="9" x2="17" y2="15" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/><polyline points="15 13 17 15 19 13" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "keyboard": '<svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="6" y1="8" x2="6.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="8" x2="10.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="8" x2="14.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="8" x2="18.01" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="6" y1="12" x2="6.01" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="12" x2="18.01" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="16" x2="14" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "check": '<svg viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "app": '<svg viewBox="0 0 24 24"><rect width="7" height="7" x="3" y="3" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="7" height="7" x="14" y="3" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="7" height="7" x="14" y="14" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="7" height="7" x="3" y="14" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "package": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m16.5 9.4-9-5.19M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="22.08" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "user": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "users": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 21v-2a4 4 0 0 0-3-3.87"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
        "user_plus": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="20" y1="8" x2="20" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="23" y1="11" x2="17" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "user_check": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><polyline points="17 11 19 13 23 9" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "user_shield": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 11v3c0 2.5-3 4-3 4s-3-1.5-3-4v-3l3-1.5z"/></svg>',
        "mouse": '<svg viewBox="0 0 24 24"><rect x="5" y="2" width="14" height="20" rx="7" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="6" x2="12" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "touchpad": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="3" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="3" y1="15" x2="21" y2="15" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="15" x2="12" y2="21" stroke="{stroke}" stroke-width="2"/></svg>',
        "usb": '<svg viewBox="0 0 24 24"><circle cx="10" cy="7" r="1.5" fill="{fill}"/><circle cx="4" cy="20" r="2" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M4.7 19.3 19 5M21 3l-3 1 2 2zM9.2 6.2 5.7 9.7a2 2 0 0 0 0 2.8l3.8 3.8a2 2 0 0 0 2.8 0l3.5-3.5"/></svg>',
        "video": '<svg viewBox="0 0 24 24"><rect x="2" y="5" width="13" height="14" rx="2.5" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="1.8"/><polygon points="15 10 21 6 21 18 15 14" fill="{fill}" fill-opacity="0.8" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="8.5" cy="12" r="2.5" fill="{stroke}"/></svg>',
        "film": '<svg viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="2.18" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="7" y1="2" x2="7" y2="22" stroke="{stroke}" stroke-width="2"/><line x1="17" y1="2" x2="17" y2="22" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="12" x2="22" y2="12" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="7" x2="7" y2="7" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="17" x2="7" y2="17" stroke="{stroke}" stroke-width="2"/><line x1="17" y1="17" x2="22" y2="17" stroke="{stroke}" stroke-width="2"/><line x1="17" y1="7" x2="22" y2="7" stroke="{stroke}" stroke-width="2"/></svg>',
        "filmstrip": '<svg viewBox="0 0 24 24"><rect x="1.8" y="4.2" width="20.4" height="15.6" rx="2.4" fill="{fill}" fill-opacity="0.10" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><rect x="4.4" y="6.1" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="8.9" y="6.1" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="13.4" y="6.1" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="17.9" y="6.1" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="4.4" y="16.2" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="8.9" y="16.2" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="13.4" y="16.2" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="17.9" y="16.2" width="1.7" height="1.7" rx="0.4" fill="{fill}" fill-opacity="0.7" stroke="none"/><rect x="4.4" y="9.0" width="3.9" height="6.0" rx="0.7" fill="{fill}" fill-opacity="0.38" stroke="none"/><rect x="10.1" y="9.0" width="3.9" height="6.0" rx="0.7" fill="{fill}" fill-opacity="0.38" stroke="none"/><rect x="15.8" y="9.0" width="3.9" height="6.0" rx="0.7" fill="{fill}" fill-opacity="0.38" stroke="none"/></svg>',
        "menu": '<svg viewBox="0 0 24 24"><line x1="3" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "list": '<svg viewBox="0 0 24 24"><line x1="8" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="6" x2="3.01" y2="6" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/><line x1="3" y1="12" x2="3.01" y2="12" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/><line x1="3" y1="18" x2="3.01" y2="18" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/></svg>',
        "grid": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect x="14" y="3" width="7" height="7" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect x="14" y="14" width="7" height="7" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/><rect x="3" y="14" width="7" height="7" rx="1.5" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "eye": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "eye_off": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "battery_charging": '<svg viewBox="0 0 24 24"><rect x="2" y="6" width="16" height="12" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="21" y1="10" x2="21" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M11 9l-3 4h4l-1 4" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "caps_lock": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m18 13-6-6-6 6"/><rect width="12" height="2.5" x="6" y="17" rx="1" fill="{stroke}" stroke="none"/></svg>',
        "user_switch": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M17 8l4 4-4 4"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 12H13"/></svg>',
        "fullscreen": '<svg viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="9 21 3 21 3 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="21 15 21 21 15 21" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="3 9 3 3 9 3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "minimize_screen": '<svg viewBox="0 0 24 24"><polyline points="4 14 10 14 10 20" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="20 10 14 10 14 4" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="14" y1="10" x2="21" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="14" x2="3" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "icon_size": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><polyline points="8 16 16 16 16 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "sort_alpha": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m3 8 3-4 3 4M6 4v16m8-8h5m-5 4h5.5M15 8h4.5a2 2 0 0 1 0 4H15V4h4.5a2 2 0 0 1 0 4"/></svg>',
        "sort_flat": '<svg viewBox="0 0 24 24"><line x1="4" y1="6" x2="20" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="12" x2="16" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="18" x2="12" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "mic": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="22" x2="16" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "mic_off": '<svg viewBox="0 0 24 24"><line x1="2" y1="2" x2="22" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M18.89 13.23A7.12 7.12 0 0 0 19 12v-2"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 10v2a7 7 0 0 0 12 5"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M15 9.34V5a3 3 0 0 0-5.68-1.33"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 9v3a3 3 0 0 0 5.12 2.12"/><line x1="12" y1="19" x2="12" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="22" x2="16" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "headphones": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3 18v-6a9 9 0 0 1 18 0v6"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/></svg>',
        "speaker": '<svg viewBox="0 0 24 24"><rect width="16" height="20" x="4" y="2" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="14" r="4" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="6" x2="12.01" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "audio": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="18" cy="16" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "layers": '<svg viewBox="0 0 24 24"><polygon points="12 2 2 7 12 12 22 7 12 2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="2 17 12 22 22 17" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="2 12 12 17 22 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "download": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="15" x2="12" y2="3" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "globe": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="2" y1="12" x2="22" y2="12" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
        "gamepad": '<svg viewBox="0 0 24 24"><line x1="6" y1="12" x2="10" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="10" x2="8" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="15" y1="13" x2="15.01" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="18" y1="11" x2="18.01" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><rect width="20" height="12" x="2" y="6" rx="6" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "music": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="18" cy="16" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "message": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
        "code": '<svg viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="8 6 2 12 8 18" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "cpu": '<svg viewBox="0 0 24 24"><rect width="16" height="16" x="4" y="4" rx="2" fill="none" stroke="{stroke}" stroke-width="2"/><rect width="6" height="6" x="9" y="9" rx="1" fill="none" stroke="{stroke}" stroke-width="2"/><path stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>',
        "compass": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="{stroke}" stroke-width="2"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" fill="{fill}" fill-opacity="0.3" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "star": '<svg viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "flame": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 3z"/></svg>',
        "briefcase": '<svg viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="7" rx="2" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/><line x1="12" y1="12" x2="12" y2="12.01" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/></svg>',
        "clipboard": '<svg viewBox="0 0 24 24"><rect width="16" height="18" x="4" y="4" rx="2" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8 4V2a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><line x1="8" y1="11" x2="16" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="15" x2="13" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "check_circle": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "harddrive": '<svg viewBox="0 0 24 24"><rect x="2.5" y="4" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="7.25" r="1.1" fill="{stroke}"/><line x1="10" y1="7.25" x2="17.5" y2="7.25" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/><rect x="2.5" y="13.5" width="19" height="6.5" rx="2" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="16.75" r="1.1" fill="{stroke}"/><line x1="10" y1="16.75" x2="17.5" y2="16.75" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/></svg>',
        "driver": '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="3" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2"/><rect x="8" y="8" width="8" height="8" rx="1.2" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/><line x1="8" y1="6" x2="8" y2="4" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="12" y1="6" x2="12" y2="4" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="16" y1="6" x2="16" y2="4" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="8" y1="18" x2="8" y2="20" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="12" y1="18" x2="12" y2="20" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="16" y1="18" x2="16" y2="20" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/></svg>',
        "gpu": '<svg viewBox="0 0 24 24"><rect x="3" y="7" width="18" height="10" rx="2.2" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><rect x="7" y="10" width="6" height="4" rx="1" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/><circle cx="15.5" cy="12" r="1.2" fill="{stroke}"/><line x1="6" y1="8" x2="6" y2="6" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="10" y1="8" x2="10" y2="6" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="6" y1="16" x2="6" y2="18" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="10" y1="16" x2="10" y2="18" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/></svg>',
        "gpu_nvidia": '<svg viewBox="0 0 24 24"><rect x="2.5" y="2.5" width="19" height="19" rx="4" fill="#76B900" fill-opacity="0.18" stroke="#76B900" stroke-width="1.8"/><path d="M12 6.5L6.2 12 12 17.5 17.8 12 12 6.5z" fill="#76B900" fill-opacity="0.95" stroke="#76B900" stroke-width="1.2" stroke-linejoin="round"/><path d="M12 9.2L8.6 12 12 14.8 15.4 12 12 9.2z" fill="#ffffff" fill-opacity="0.95"/></svg>',
        "gpu_intel": '<svg viewBox="0 0 24 24"><rect x="2.5" y="2.5" width="19" height="19" rx="4" fill="#0071C5" fill-opacity="0.18" stroke="#0071C5" stroke-width="1.8"/><circle cx="12" cy="12" r="4.8" fill="#0071C5" fill-opacity="0.95"/><circle cx="12" cy="12" r="2.2" fill="#ffffff"/><text x="12" y="10.2" font-family="sans-serif" font-size="3.2" font-weight="900" fill="#0071C5" text-anchor="middle">intel</text></svg>',
        "gpu_amd": '<svg viewBox="0 0 24 24"><rect x="2.5" y="2.5" width="19" height="19" rx="4" fill="#ED1C24" fill-opacity="0.18" stroke="#ED1C24" stroke-width="1.8"/><path d="M7 8.5l5 2 5-2v7l-5 2-5-2v-7z" fill="#ED1C24" fill-opacity="0.95" stroke="#ffffff" stroke-width="0.9" stroke-linejoin="round"/><text x="12" y="14.2" font-family="sans-serif" font-size="4.5" font-weight="900" fill="#ffffff" text-anchor="middle">A</text></svg>',
        "wrench": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.7 6.3a3.5 3.5 0 0 0-4.95 4.95l-4.2 4.2a1.2 1.2 0 0 0 1.7 1.7l4.2-4.2A3.5 3.5 0 0 0 14.7 6.3z"/><circle cx="14.2" cy="9.8" r="1" fill="{stroke}"/></svg>',
        "activity": '<svg viewBox="0 0 24 24"><polyline points="3 12 7 12 9 7 13 17 15 12 21 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><rect x="2" y="3" width="20" height="18" rx="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
        "notepad": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2"/><line x1="8" y1="8" x2="16" y2="8" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="12" x2="16" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="16" x2="13" y2="16" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M16 19l3-3-3-3" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "bold": '<svg viewBox="0 0 24 24"><path d="M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "italic": '<svg viewBox="0 0 24 24"><line x1="19" y1="4" x2="10" y2="4" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="14" y1="20" x2="5" y2="20" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="15" y1="4" x2="9" y2="20" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "underline": '<svg viewBox="0 0 24 24"><path d="M6 3v7a6 6 0 0 0 12 0V3" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><line x1="4" y1="21" x2="20" y2="21" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "strikethrough": '<svg viewBox="0 0 24 24"><path d="M16 4H9a4 4 0 0 0-4 4c0 2 1.5 3.5 4 4h7a4 4 0 0 1 0 8H7" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="4" y1="12" x2="20" y2="12" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
        "align_left": '<svg viewBox="0 0 24 24"><line x1="17" y1="10" x2="3" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="15" y1="18" x2="3" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_center": '<svg viewBox="0 0 24 24"><line x1="18" y1="10" x2="6" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="18" x2="8" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_right": '<svg viewBox="0 0 24 24"><line x1="21" y1="10" x2="7" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="18" x2="9" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "align_justify": '<svg viewBox="0 0 24 24"><line x1="21" y1="10" x2="3" y2="10" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="6" x2="3" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="14" x2="3" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="21" y1="18" x2="3" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "list_bullet": '<svg viewBox="0 0 24 24"><line x1="8" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="4" cy="6" r="1.5" fill="{stroke}"/><circle cx="4" cy="12" r="1.5" fill="{stroke}"/><circle cx="4" cy="18" r="1.5" fill="{stroke}"/></svg>',
        "list_number": '<svg viewBox="0 0 24 24"><line x1="10" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="18" x2="21" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><text x="4" y="8" font-family="sans-serif" font-size="6.5" font-weight="900" fill="{stroke}" text-anchor="middle">1</text><text x="4" y="14" font-family="sans-serif" font-size="6.5" font-weight="900" fill="{stroke}" text-anchor="middle">2</text><text x="4" y="20" font-family="sans-serif" font-size="6.5" font-weight="900" fill="{stroke}" text-anchor="middle">3</text></svg>',
        "save": '<svg viewBox="0 0 24 24"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 21 17 13 7 13 7 21" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="7 3 7 8 15 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "save_as": '<svg viewBox="0 0 24 24"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 21 17 13 7 13 7 21" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="3" x2="12" y2="8" stroke="{stroke}" stroke-width="2"/></svg>',
        "file_new": '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="12" x2="12" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="9" y1="15" x2="15" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "undo": '<svg viewBox="0 0 24 24"><path d="M3 7v6h6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "redo": '<svg viewBox="0 0 24 24"><path d="M21 7v6h-6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3l3 2.7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "markdown": '<svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="3" fill="none" stroke="{stroke}" stroke-width="2"/><polyline points="5 15 5 9 8 12 11 9 11 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="16" y1="9" x2="16" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><polyline points="13 12 16 15 19 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "text_color": '<svg viewBox="0 0 24 24"><line x1="4" y1="20" x2="20" y2="20" stroke="{stroke}" stroke-width="3" stroke-linecap="round"/><polyline points="6 16 12 4 18 16" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="8" y1="12" x2="16" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "highlighter": '<svg viewBox="0 0 24 24"><path d="m9 11-6 6v3h3l6-6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="m22 2-7 7-4-4 7-7a2.828 2.828 0 1 1 4 4z" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "word_wrap": '<svg viewBox="0 0 24 24"><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="12" x2="15" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><path d="M15 12h4a3 3 0 0 1 0 6h-6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="16 15 13 18 16 21" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="3" y1="18" x2="9" y2="18" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "clear_format": '<svg viewBox="0 0 24 24"><polyline points="4 7 4 4 20 4 20 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="4" x2="12" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="16" x2="22" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="22" y1="16" x2="16" y2="22" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "scissors": '<svg viewBox="0 0 24 24"><circle cx="6" cy="6" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="6" cy="18" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="20" y1="4" x2="8.12" y2="15.88" stroke="{stroke}" stroke-width="2"/><line x1="14.47" y1="14.48" x2="20" y2="20" stroke="{stroke}" stroke-width="2"/><line x1="8.12" y1="8.12" x2="12" y2="12" stroke="{stroke}" stroke-width="2"/></svg>',
        "cut": '<svg viewBox="0 0 24 24"><circle cx="6" cy="6" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="6" cy="18" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="20" y1="4" x2="8.12" y2="15.88" stroke="{stroke}" stroke-width="2"/><line x1="14.47" y1="14.48" x2="20" y2="20" stroke="{stroke}" stroke-width="2"/><line x1="8.12" y1="8.12" x2="12" y2="12" stroke="{stroke}" stroke-width="2"/></svg>',
        "mail": '<svg viewBox="0 0 24 24"><rect width="20" height="16" x="2" y="4" rx="2" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
        "mail_open": '<svg viewBox="0 0 24 24"><path d="M21.2 8.4c.5.38.8.97.8 1.6v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V10c0-.63.3-1.22.8-1.6l8-6a2 2 0 0 1 2.4 0l8 6z" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="m22 10-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 10" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "inbox": '<svg viewBox="0 0 24 24"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "send": '<svg viewBox="0 0 24 24"><line x1="22" y1="2" x2="11" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polygon points="22 2 15 22 11 13 2 9 22 2" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "share": '<svg viewBox="0 0 24 24"><circle cx="18" cy="5" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="6" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><circle cx="18" cy="19" r="3" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "draft": '<svg viewBox="0 0 24 24"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="m15 5 4 4" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "star_filled": '<svg viewBox="0 0 24 24"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" fill="{stroke}" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "paperclip": '<svg viewBox="0 0 24 24"><path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l7.88-7.88" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "reply": '<svg viewBox="0 0 24 24"><polyline points="9 17 4 12 9 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M20 18v-2a4 4 0 0 0-4-4H4" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "reply_all": '<svg viewBox="0 0 24 24"><polyline points="7 17 2 12 7 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="12 17 7 12 12 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M22 18v-2a4 4 0 0 0-4-4H7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "forward_mail": '<svg viewBox="0 0 24 24"><polyline points="15 17 20 12 15 7" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 18v-2a4 4 0 0 1 4-4h12" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "archive": '<svg viewBox="0 0 24 24"><rect width="20" height="5" x="2" y="3" rx="1" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="10" y1="12" x2="14" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "archive_manager": '<svg viewBox="0 0 24 24"><path d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linejoin="round"/><line x1="12" y1="7" x2="12" y2="21" stroke="{stroke}" stroke-width="1.8" stroke-dasharray="1.2 1.4" stroke-linecap="round"/><rect x="10.2" y="12" width="3.6" height="4.5" rx="1" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/><circle cx="12" cy="14.2" r="0.7" fill="{stroke}"/></svg>',
        "spam": '<svg viewBox="0 0 24 24"><polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="8" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="16" r="1" fill="{stroke}"/></svg>',
        "school": '<svg viewBox="0 0 24 24"><path d="M22 10v6M2 10l10-5 10 5-10 5z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 12v5c3 3 9 3 12 0v-5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "tag": '<svg viewBox="0 0 24 24"><path d="M12 2H2v10l9.29 9.29a2 2 0 0 0 2.83 0l6.59-6.59a2 2 0 0 0 0-2.83Z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="7" cy="7" r="1.5" fill="{stroke}"/></svg>',
        "printer": '<svg viewBox="0 0 24 24"><polyline points="6 9 6 2 18 2 18 9" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><rect width="12" height="8" x="6" y="14" rx="1" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2"/></svg>',
        "delete": '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="11" x2="14" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "rotate_right": '<svg viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>',
        "rotate_left": '<svg viewBox="0 0 24 24"><polyline points="1 4 1 10 7 10" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3.51 15a9 9 0 1 0 2.12-9.36L1 10"/></svg>',
        "edit": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>',
        "exit-fullscreen": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8 3v3a2 2 0 0 1-2 2H3"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M21 8h-3a2 2 0 0 1-2-2V3"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M3 16h3a2 2 0 0 1 2 2v3"/><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M16 21v-3a2 2 0 0 1 2-2h3"/></svg>',
        "alert_triangle": '<svg viewBox="0 0 24 24"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="9" x2="12" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="17" r="1" fill="{stroke}"/></svg>',
        "info": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="16" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="8" r="1" fill="{stroke}"/></svg>',
        "alert_circle": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="{fill}" fill-opacity="0.15" stroke="{stroke}" stroke-width="2"/><line x1="12" y1="8" x2="12" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="16" r="1" fill="{stroke}"/></svg>',
        "shield": '<svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" fill="{fill}" fill-opacity="0.2" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "file": '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "folder_open": '<svg viewBox="0 0 24 24"><path d="m6 14 1.45-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.55 6a2 2 0 0 1-1.94 1.5H4a2 2 0 0 1-2-2V5c0-1.1.9-2 2-2h3.93a2 2 0 0 1 1.66.9l.82 1.2a2 2 0 0 0 1.66.9H18a2 2 0 0 1 2 2v2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "zoom_in": '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="21" y1="21" x2="16.65" y2="16.65" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="11" y1="8" x2="11" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="11" x2="14" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "zoom_out": '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="21" y1="21" x2="16.65" y2="16.65" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="11" x2="14" y2="11" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
        "refresh_cw": '<svg viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="1 20 1 14 7 14" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "maximize": '<svg viewBox="0 0 24 24"><path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "check_square": '<svg viewBox="0 0 24 24"><polyline points="9 11 12 14 22 4" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow_up_right": '<svg viewBox="0 0 24 24"><line x1="7" y1="17" x2="17" y2="7" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="7 7 17 7 17 17" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "minus": '<svg viewBox="0 0 24 24"><line x1="5" y1="12" x2="19" y2="12" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/></svg>',
    }

    # Common aliases & Standard XDG Desktop icon mappings
    ALIASES = {
        # File & Document aliases
        "file": "file",
        "file-plus": "file_plus",
        "file_plus": "file_plus",
        "file-text": "file_text",
        "file_text": "file_text",
        "file-plain": "file_plain",
        "file-pdf": "file_pdf",
        "file-doc": "file_doc",
        "file-sheet": "file_sheet",
        "file-slide": "file_slide",
        "file-code": "file_code",
        "print": "printer",
        "printer": "printer",
        "share": "share",
        "delete": "delete",
        "trash": "delete",
        "edit": "edit",
        "rotate-right": "rotate_right",
        "rotate_right": "rotate_right",
        "rotate-left": "rotate_left",
        "rotate_left": "rotate_left",
        "fullscreen": "maximize",
        "exit-fullscreen": "exit-fullscreen",
        "folder-open": "folder_open",
        "folder_open": "folder_open",
        "folder-plus": "folder_plus",

        # Directional & Chevron aliases (hyphen <-> underscore)
        "chevron-right": "chevron_right",
        "chevron-left": "chevron_left",
        "chevron-up": "chevron_up",
        "chevron-down": "chevron_down",
        "arrow-right": "arrow_right",
        "arrow-left": "arrow_left",
        "arrow-up": "arrow_up",
        "arrow-down": "arrow_down",
        "arrow-up-right": "arrow_up_right",
        "arrow_up_right": "arrow_up_right",

        # View, Zoom & Action aliases
        "zoom-in": "zoom_in",
        "zoom_in": "zoom_in",
        "zoom-out": "zoom_out",
        "zoom_out": "zoom_out",
        "refresh-cw": "refresh_cw",
        "refresh_cw": "refresh_cw",
        "rotate-cw": "refresh_cw",
        "reset-zoom": "refresh_cw",
        "maximize": "maximize",
        "toggle-fullscreen": "maximize",
        "check-square": "check_square",
        "check_square": "check_square",
        "select-all": "check_square",
        "select_all": "check_square",

        "warning": "alert_triangle",
        "alert": "alert_triangle",
        "dialog-warning": "alert_triangle",
        "dialog-information": "info",
        "dialog-error": "alert_circle",
        "help_circle": "help",
        "help-circle": "help",
        "question": "help",
        "question-circle": "help",
        "vitre-mail": "mail",
        "vitre_mail": "mail",
        "email": "mail",
        "internet-mail": "mail",
        "vitre-quickstart": "quickstart",
        "vitre_quickstart": "quickstart",
        "help-browser": "quickstart",
        "system-help": "quickstart",
        "vitre-calculator": "calculator",
        "vitre_calculator": "calculator",
        "calculator": "calculator",
        "accessories-calculator": "calculator",
        "calc": "calculator",
        "home": "home",
        "homepage": "home",
        "vitre-clock": "time",
        "vitre_clock": "time",
        "clock": "time",
        "time": "time",
        "datetime": "time",
        "date-time": "time",
        "preferences-system-time": "time",
        "alarm": "alarm",
        "timer": "timer",
        "stopwatch": "stopwatch",
        "accessories-clock": "time",
        "vitre-camera": "camera",
        "vitre_camera": "camera",
        "vitre-notepad": "notepad",
        "vitre_notepad": "notepad",
        "notepad": "notepad",
        "text-editor": "notepad",
        "accessories-text-editor": "notepad",
        "microphone": "mic",
        "microphone_off": "mic_off",
        "mic-off": "mic_off",
        "audio-input-microphone-muted": "mic_off",
        "x": "window_close",
        "close": "window_close",
        "file_audio": "audio",
        "downloads": "download",
        "documents": "documents",
        "document": "documents",
        "folder-documents": "documents",
        "monitor": "display",
        "desktop": "display",
        "computer": "display",
        "video": "video",
        "videos": "video",
        "film": "film",
        "filmstrip": "filmstrip",
        "film-strip": "filmstrip",
        "film_strip": "filmstrip",
        "thumbnail-strip": "filmstrip",
        "thumbnail_strip": "filmstrip",
        "list": "list",
        "menu": "menu",
        "grid": "grid",
        "edit": "edit",
        "quick_cmd": "zap",
        "bolt": "zap",
        "lightning": "zap",
        "magnifier": "search",
        "gear": "settings",
        "close_btn": "window_close",
        "min": "window_minimize",
        "max": "window_maximize",
        "restore": "window_restore",
        "add": "plus",
        "mouse_pointer": "mouse",
        "trackpad": "touchpad",
        "pointing-device": "mouse",
        "input-mouse": "mouse",
        "input-touchpad": "touchpad",
        "preferences-desktop-peripherals": "mouse",
        "account": "user",
        "avatar": "user",
        "user-accounts": "user",
        "users-accounts": "user",
        "system-users": "user",
        "system-software-install": "store",
        "software-store": "store",
        "org.gnome.Software": "store",
        "package-x-generic": "package",
        "system-file-manager": "folder",
        "inode-directory": "folder",
        "org.gnome.Nautilus": "folder",
        "nautilus": "folder",
        "thunar": "folder",
        "dolphin": "folder",
        "utilities-terminal": "terminal",
        "org.gnome.Terminal": "terminal",
        "xterm": "terminal",
        "konsole": "terminal",
        "preferences-system": "settings",
        "systemsettings": "settings",
        "org.gnome.Settings": "settings",
        "gnome-control-center": "settings",
        "system-search": "search",
        "web-browser": "globe",
        "internet-web-browser": "globe",
        "browser": "globe",
        "internet": "globe",
        "text-editor": "file_plus",
        "accessories-text-editor": "file_plus",
        "multimedia-audio-player": "music",
        "audio-player": "music",
        "music": "music",
        "games": "gamepad",
        "gaming": "gamepad",
        "game": "gamepad",
        "steam": "gamepad",
        "chat": "message",
        "discord": "message",
        "telegram": "message",
        "code-editor": "code",
        "image-viewer": "image",
        "eog": "image",
        "gwenview": "image",
        "system-help": "info",
        "help-browser": "info",
        "system-lock-screen": "lock",
        "system-log-out": "log_out",
        "system-reboot": "refresh",
        "system-shutdown": "power",
        "application-x-executable": "app",
        "application-default-icon": "app",
        "vitre-settings": "settings",
        "vitre-terminal": "terminal",
        "vitre-store": "store",
        "vitre-files": "folder",
        "vitre-sysman": "sysman",
        "vitre-diskman": "storage",
        "vitre_diskman": "storage",
        "diskman": "storage",
        "disks": "storage",
        "storage": "storage",
        "harddrive": "storage",
        "hard-drive": "storage",
        "hdd": "storage",
        "disk": "storage",
        "drive": "storage",
        "drive-harddisk": "storage",
        "preferences-system-storage": "storage",
        "vitre-drivers": "driver",
        "vitre_drivers": "driver",
        "drivers": "driver",
        "vitre-photos": "image",
        "vitre_photos": "image",
        "photos": "image",
        "gpu": "gpu",
        "nvidia": "gpu_nvidia",
        "intel-gpu": "gpu_intel",
        "amd-gpu": "gpu_amd",
        "vitre-screcorder": "camera-video",
        "vitre-scsaver": "camera-video",
        "scsaver": "camera-video",
        "camera-video": "camera-video",
        "camera_video": "camera-video",
        "screencast": "camera-video",
        "screen-recorder": "camera-video",
        "screen_recorder": "camera-video",
        "screen-recording": "camera-video",
        "screen_recording": "camera-video",
        "recorder": "camera-video",
        "media-record": "record",
        "accessories-screenshot": "screenshot",
        "org.gnome.Screenshot": "screenshot",
        "applets-screenshooter": "screenshot",
        "screenshot": "screenshot",
        "camera": "camera",
        "camera-photo": "camera",
        "sysman": "sysman",
        "system-manager": "sysman",
        "system_manager": "sysman",
        "administrator": "sysman",
        "task-manager": "sysman",
        "gnome-system-monitor": "sysman",
        "utilities-system-monitor": "sysman",
        "file_image": "image",
        "file_video": "video",
        "file_audio": "volume_high",
        "audio": "volume_high",
        "archive": "archive_manager",
        "archive_manager": "archive_manager",
        "archive-manager": "archive_manager",
        "vitre-archive": "archive_manager",
        "file-roller": "archive_manager",
        "org.gnome.FileRoller": "archive_manager",
        "compressed": "archive_manager",
        "document-text": "file_text",
        "file_pdf": "file_pdf",
        "pdf": "file_pdf",
        "file_doc": "file_doc",
        "file_word": "file_doc",
        "doc": "file_doc",
        "docx": "file_doc",
        "odt": "file_doc",
        "file_sheet": "file_sheet",
        "file_excel": "file_sheet",
        "table": "file_sheet",
        "xls": "file_sheet",
        "xlsx": "file_sheet",
        "csv": "file_sheet",
        "file_slide": "file_slide",
        "file_ppt": "file_slide",
        "file_powerpoint": "file_slide",
        "presentation": "file_slide",
        "ppt": "file_slide",
        "pptx": "file_slide",
        "file_code": "file_code",
        "fire": "flame",
        "productivity": "briefcase",
        "py": "file_code",
        "js": "file_code",
        "ts": "file_code",
        "html": "file_code",
        "css": "file_code",
        "json": "file_code",
        "sh": "file_code",
        "file_text": "file_text",
        "txt": "file_text",
        "text": "file_text",
        "md": "file_text",
        "log": "file_text",
        "file_plain": "file_plain",
        "plain": "file_plain",
        "blank": "file_plain",
        "backward": "backward",
        "forward": "forward",
        "rewind": "backward",
        "fast_forward": "forward",
        "fast-forward": "forward",
        "chevrons_left": "backward",
        "chevrons-left": "backward",
        "chevrons_right": "forward",
        "chevrons-right": "forward",
        "skip_back": "skip_back",
        "skip-back": "skip_back",
        "skip_forward": "skip_forward",
        "skip-forward": "skip_forward",
        "repeat": "repeat",
        "media-playlist-repeat": "repeat",
        "media-seek-backward": "backward",
        "media-seek-forward": "forward",
        "media-skip-backward": "skip_back",
        "media-skip-forward": "skip_forward",
    }

    # Standard Freedesktop / XDG icon candidate names for system icon themes (e.g. Adwaita)
    SYSTEM_ICON_CANDIDATES = {
        "calculator": ["accessories-calculator", "calc", "gnome-calculator", "kcalc", "calculator", "accessories-calculator-symbolic"],
        "notepad": ["accessories-text-editor", "text-editor", "org.gnome.TextEditor", "gedit", "kwrite", "notepad", "accessories-text-editor-symbolic"],
        "mail": ["internet-mail", "mail-client", "thunderbird", "evolution", "org.gnome.Evolution", "mail", "internet-mail-symbolic"],
        "clock": ["preferences-system-time", "org.gnome.clocks", "gnome-clocks", "kclock", "clock", "accessories-clock", "preferences-system-time-symbolic"],
        "folder": ["folder", "inode-directory", "folder-documents", "folder-symbolic"],
        "folder_plus": ["folder-new", "folder", "folder-new-symbolic"],
        "home": ["user-home", "go-home", "folder-home", "home", "user-home-symbolic"],
        "trash": ["user-trash", "user-trash-full", "trashcan_empty", "trash", "user-trash-symbolic"],
        "terminal": ["utilities-terminal", "terminal", "org.gnome.Terminal", "xterm", "utilities-terminal-symbolic"],
        "settings": ["preferences-system", "system-settings", "org.gnome.Settings", "settings", "preferences-system-symbolic"],
        "store": ["system-software-install", "software-store", "package-install", "store", "system-software-install-symbolic"],
        "image": ["image-x-generic", "image", "image-viewer", "image-x-generic-symbolic"],
        "video": ["video-x-generic", "video", "multimedia-video-player", "video-x-generic-symbolic"],
        "audio": ["audio-x-generic", "audio-volume-high", "sound", "audio-x-generic-symbolic"],
        "package": ["package-x-generic", "archive", "application-x-tar", "application-zip", "package-x-generic-symbolic"],
        "file_pdf": ["application-pdf", "x-office-document", "application-x-pdf", "pdf", "application-pdf-symbolic"],
        "file_doc": [
            "application-vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application-msword",
            "x-office-document",
            "application-vnd.oasis.opendocument.text",
            "document",
            "x-office-document-symbolic",
        ],
        "file_sheet": [
            "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "x-office-spreadsheet",
            "application-vnd.ms-excel",
            "application-vnd.oasis.opendocument.spreadsheet",
            "x-office-spreadsheet-symbolic",
        ],
        "file_slide": [
            "application-vnd.openxmlformats-officedocument.presentationml.presentation",
            "x-office-presentation",
            "application-vnd.ms-powerpoint",
            "application-vnd.oasis.opendocument.presentation",
            "x-office-presentation-symbolic",
        ],
        "file_code": ["text-x-script", "text-x-generic", "text-x-source", "text-x-python", "text-x-c", "text-x-generic-symbolic"],
        "file_text": ["text-plain", "text-x-generic", "accessories-text-editor", "text-x-generic-symbolic"],
        "file_plain": ["text-x-generic", "application-octet-stream", "text-x-generic-symbolic"],
        "file_plus": ["document-new", "text-x-generic", "accessories-text-editor"],
        "zap": ["application-x-executable", "system-run", "utilities-terminal"],
        "app": ["application-x-executable", "application-default-icon", "system-run"],
        "sysman": ["utilities-system-monitor", "gnome-system-monitor", "system-monitor", "task-manager", "sysman", "vitre-sysman"],
        "harddrive": ["drive-harddisk", "gnome-disks", "disk-utility", "harddrive", "disks", "vitre-diskman"],
        "windows": ["windows", "win", "win11", "win10", "microsoft-windows"],
        "linux": ["linux", "tux", "distro-logo", "gnu-linux"],
        "camera-video": ["camera-video", "screencast", "screen-recorder", "media-record", "video-camera", "camera-video-symbolic"],
        "camera": ["camera-photo", "camera", "accessories-screenshot", "camera-photo-symbolic"],
        "screenshot": ["accessories-screenshot", "org.gnome.Screenshot", "applets-screenshooter", "screenshot", "camera-photo"],
    }

    # ----------------------------------------------------------------------- #
    # Icon Themes Engine (Vitre Modern, Vitre Neon, Vitre Pastel & System)
    # ----------------------------------------------------------------------- #
    _current_theme = "vitre-default"

    # Faz 1: render edilmiş ikon önbelleği. pixmap() her çağrıda QSvgRenderer +
    # QPainter ile yeniden çiziyordu (snapshot başına panel ikonları, her
    # repaint'te bildirim zili vb.). Aynı pikseller önbellekten döner.
    _pixmap_cache: dict = {}
    _PIXMAP_CACHE_MAX = 256

    VITRE_THEMES = {
        "vitre-default": {
            "id": "vitre-default",
            "name": "Vitre Modern",
            "description": "Solid filled interiors, bold matte surfaces and high-legibility badges",
            "accent": "#38bdf8",
            "badge": "Default",
            "colors": {
                "folder": "#38bdf8",
                "folder_plus": "#38bdf8",
                "home": "#38bdf8",
                "image": "#a855f7",
                "video": "#f43f5e",
                "audio": "#10b981",
                "package": "#f59e0b",
                "file_plus": "#60a5fa",
                "file_pdf": "#ef4444",
                "file_doc": "#2563eb",
                "file_sheet": "#10b981",
                "file_slide": "#f97316",
                "file_code": "#8b5cf6",
                "file_text": "#334155",
                "file_plain": "#94a3b8",
                "terminal": "#38bdf8",
                "calculator": "#38bdf8",
                "notepad": "#38bdf8",
                "mail": "#0284c7",
                "clock": "#38bdf8",
                "settings": "#38bdf8",
                "trash": "#ef4444",
                "zap": "#38bdf8",
                "store": "#38bdf8",
                "sysman": "#38bdf8",
                "camera-video": "#38bdf8",
                "camera": "#0ea5e9",
                "screencast": "#38bdf8",
                "driver": "#38bdf8",
                "gpu": "#38bdf8",
                "gpu_nvidia": "#76B900",
                "gpu_intel": "#0071C5",
                "gpu_amd": "#ED1C24",
                "harddrive": "#38bdf8",
                "archive_manager": "#f59e0b",
                "archive": "#f59e0b",
            }
        },
        "vitre-neon": {
            "id": "vitre-neon",
            "name": "Vitre Neon",
            "description": "Classic Modern linework in futuristic neon colors, electric glow and high contrast",
            "accent": "#00f5d4",
            "badge": "Cyber / Neon",
            "colors": {
                "folder": "#00f5d4",
                "folder_plus": "#00f5d4",
                "home": "#00f5d4",
                "image": "#ff007f",
                "video": "#ff5400",
                "audio": "#00f5d4",
                "package": "#fee440",
                "file_plus": "#4361ee",
                "file_pdf": "#ff0055",
                "file_doc": "#00b4d8",
                "file_sheet": "#00f5d4",
                "file_slide": "#ff5400",
                "file_code": "#c77dff",
                "file_text": "#72efdd",
                "file_plain": "#48cae4",
                "terminal": "#39ff14",
                "calculator": "#39ff14",
                "notepad": "#fee440",
                "mail": "#ff007f",
                "clock": "#fee440",
                "settings": "#c084fc",
                "trash": "#ff0055",
                "zap": "#fee440",
                "store": "#00f5d4",
                "sysman": "#c084fc",
                "camera-video": "#ff007f",
                "camera": "#00f5d4",
                "screencast": "#00f5d4",
                "driver": "#00f5d4",
                "gpu": "#00f5d4",
                "gpu_nvidia": "#76B900",
                "gpu_intel": "#0071C5",
                "gpu_amd": "#ED1C24",
                "harddrive": "#00f5d4",
                "archive_manager": "#fee440",
                "archive": "#fee440",
            }
        },
        "vitre-pastel": {
            "id": "vitre-pastel",
            "name": "Vitre Pastel",
            "description": "Warm honey yellow folders, mint and peach accents, matte minimalist design",
            "accent": "#fcd34d",
            "badge": "Pastel / Minimal",
            "colors": {
                "folder": "#fcd34d",
                "folder_plus": "#fcd34d",
                "home": "#fcd34d",
                "image": "#f472b6",
                "video": "#fb7185",
                "audio": "#6ee7b7",
                "package": "#fdba74",
                "file_plus": "#93c5fd",
                "file_pdf": "#fca5a5",
                "file_doc": "#93c5fd",
                "file_sheet": "#6ee7b7",
                "file_slide": "#fdba74",
                "file_code": "#c084fc",
                "file_text": "#64748b",
                "file_plain": "#cbd5e1",
                "terminal": "#94a3b8",
                "calculator": "#6ee7b7",
                "notepad": "#fdba74",
                "mail": "#93c5fd",
                "clock": "#fcd34d",
                "settings": "#a78bfa",
                "trash": "#fca5a5",
                "zap": "#c084fc",
                "store": "#93c5fd",
                "sysman": "#a78bfa",
                "camera-video": "#fb7185",
                "camera": "#f472b6",
                "screencast": "#fcd34d",
                "driver": "#38bdf8",
                "gpu": "#38bdf8",
                "gpu_nvidia": "#76B900",
                "gpu_intel": "#0071C5",
                "gpu_amd": "#ED1C24",
                "harddrive": "#a78bfa",
                "archive_manager": "#fdba74",
                "archive": "#fdba74",
            }
        }
    }

    SYSTEM_THEME_COLORS = {
        "Adwaita": {
            "folder": "#3584e4",
            "folder_plus": "#3584e4",
            "home": "#3584e4",
            "image": "#1c71d8",
            "video": "#62a0ea",
            "audio": "#26a269",
            "package": "#c64600",
            "file_plus": "#77767b",
            "file_pdf": "#e01b24",
            "file_doc": "#1c71d8",
            "file_sheet": "#26a269",
            "file_slide": "#e66100",
            "file_code": "#9141ac",
            "file_text": "#4a4a49",
            "file_plain": "#9a9996",
            "terminal": "#241f31",
            "settings": "#77767b",
            "trash": "#3584e4",
            "zap": "#e66100",
            "store": "#3584e4",
            "sysman": "#3584e4",
            "notepad": "#3584e4",
            "calculator": "#3584e4",
            "mail": "#3584e4",
            "harddrive": "#77767b",
            "clock": "#3584e4",
            "camera": "#77767b",
        }
    }

    THEME_SVGS = {
        "vitre-neon": {
            "folder": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linejoin="round" d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/><line x1="2" y1="11" x2="22" y2="11" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/></svg>',
            "image": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="3" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2"/><polygon points="3 17 8 11 13 16 17 12 21 16 21 21 3 21" fill="{fill}" fill-opacity="0.5"/><circle cx="8" cy="8" r="2.5" fill="{fill}" stroke="{stroke}" stroke-width="1"/></svg>',
            "video": '<svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="3" fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2"/><polygon points="10 8 16 12 10 16" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/></svg>',
            "terminal": '<svg viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="18" rx="3" fill="#031503" stroke="{stroke}" stroke-width="2"/><polyline points="6 12 10 9 6 6" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/><line x1="12" y1="13" x2="17" y2="13" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/></svg>',
            "package": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>',
            "file_code": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.16" stroke="{stroke}" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="{fill}" fill-opacity="0.9"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">&lt;/&gt;</text></svg>',
            "file_plus": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.16" stroke="{stroke}" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="{stroke}" stroke-width="2"/><line x1="8" y1="13" x2="16" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="17" x2="13" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
            "file_pdf": '<svg viewBox="0 0 24 24"><path fill="#ff0055" fill-opacity="0.16" stroke="#ff0055" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#ff0055" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#ff0055"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">PDF</text></svg>',
            "file_doc": '<svg viewBox="0 0 24 24"><path fill="#00b4d8" fill-opacity="0.16" stroke="#00b4d8" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#00b4d8" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#00b4d8"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">DOC</text></svg>',
            "file_sheet": '<svg viewBox="0 0 24 24"><path fill="#00f5d4" fill-opacity="0.16" stroke="#00f5d4" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#00f5d4" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#00f5d4"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">XLS</text></svg>',
            "file_slide": '<svg viewBox="0 0 24 24"><path fill="#ff5400" fill-opacity="0.16" stroke="#ff5400" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#ff5400" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#ff5400"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">PPT</text></svg>',
            "file_text": '<svg viewBox="0 0 24 24"><path fill="#72efdd" fill-opacity="0.16" stroke="#72efdd" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#72efdd" stroke-width="2"/><rect x="4" y="11" width="16" height="7" rx="1.5" fill="#72efdd"/><text x="12" y="16.3" font-family="sans-serif" font-size="5.2" font-weight="900" fill="#ffffff" text-anchor="middle">TXT</text></svg>',
            "sysman": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="7.5 12.5 10 10 12 12 14.5 9.5 16.5 11.5" fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="7.5" y1="15.5" x2="16.5" y2="15.5" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><circle cx="10" cy="10" r="1.1" fill="{stroke}"/><circle cx="14.5" cy="9.5" r="1.1" fill="{stroke}"/></svg>',
            "file_plain": '<svg viewBox="0 0 24 24"><path fill="#48cae4" fill-opacity="0.1" stroke="#48cae4" stroke-width="2" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="none" stroke="#48cae4" stroke-width="2"/></svg>',
            "settings": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3" fill="{fill}" fill-opacity="0.25" stroke="{stroke}" stroke-width="2"/></svg>',
            "home": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "trash": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="14" y1="11" x2="14" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
            "store": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><line x1="3" y1="6" x2="21" y2="6" stroke="{stroke}" stroke-width="2"/><path fill="none" stroke="{stroke}" stroke-width="2" d="M16 10a4 4 0 0 1-8 0"/></svg>',
            "notepad": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6z"/><polyline points="14 2 14 8 20 8" fill="{fill}" fill-opacity="0.4" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="8" y1="13" x2="16" y2="13" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="17" x2="13" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="16" cy="17" r="1.2" fill="{stroke}"/></svg>',
            "calculator": '<svg viewBox="0 0 24 24"><rect x="4" y="2" width="16" height="20" rx="3" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><rect x="7" y="5" width="10" height="4.5" rx="1" fill="#031503" stroke="{stroke}" stroke-width="1.5"/><line x1="9" y1="7.25" x2="14" y2="7.25" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round"/><circle cx="8" cy="12.5" r="1.2" fill="{stroke}"/><circle cx="12" cy="12.5" r="1.2" fill="{stroke}"/><circle cx="16" cy="12.5" r="1.2" fill="{stroke}"/><circle cx="8" cy="16" r="1.2" fill="{stroke}"/><circle cx="12" cy="16" r="1.2" fill="{stroke}"/><circle cx="16" cy="16" r="1.2" fill="{stroke}"/><line x1="8" y1="19" x2="16" y2="19" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/></svg>',
            "mail": '<svg viewBox="0 0 24 24"><rect width="20" height="15" x="2" y="4.5" rx="2.5" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="2 6.5 12 13 22 6.5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="2" y1="19" x2="8" y2="13.5" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><line x1="22" y1="19" x2="16" y2="13.5" stroke="{stroke}" stroke-width="1.6" stroke-linecap="round"/><circle cx="12" cy="13" r="1.5" fill="{stroke}"/></svg>',
            "harddrive": '<svg viewBox="0 0 24 24"><rect x="3" y="3.5" width="18" height="17" rx="3" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><circle cx="12" cy="10" r="4.5" fill="none" stroke="{stroke}" stroke-width="1.8"/><circle cx="12" cy="10" r="1.5" fill="{stroke}"/><line x1="12" y1="10" x2="15.5" y2="13.5" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round"/><line x1="6" y1="17" x2="10" y2="17" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="14" cy="17" r="1.2" fill="{stroke}"/><circle cx="17.5" cy="17" r="1.2" fill="{stroke}"/></svg>',
            "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2"/><polyline points="12 6.5 12 12 16 12" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="4.5" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="19.5" x2="12" y2="21" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="12" x2="4.5" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><line x1="19.5" y1="12" x2="21" y2="12" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="12" r="1.6" fill="{stroke}"/></svg>',
            "camera": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.20" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3.8" fill="none" stroke="{stroke}" stroke-width="1.8"/><circle cx="12" cy="13" r="1.8" fill="{stroke}"/><circle cx="17.5" cy="9.5" r="1.2" fill="{stroke}"/></svg>',
            "archive_manager": '<svg viewBox="0 0 24 24"><path fill="{fill}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><line x1="2" y1="10" x2="22" y2="10" stroke="{stroke}" stroke-width="1.4" stroke-linecap="round"/><line x1="12" y1="7" x2="12" y2="20" stroke="{stroke}" stroke-width="1.8" stroke-dasharray="1.2 1.4" stroke-linecap="round"/><rect x="10.2" y="12.5" width="3.6" height="4.5" rx="1" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/><circle cx="12" cy="14.7" r="0.8" fill="{stroke}"/></svg>',
        },
        "vitre-default": {
            "folder": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#ffffff" fill-opacity="0.30" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/></svg>',
            "folder_plus": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#ffffff" fill-opacity="0.30" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/><line x1="12" y1="12" x2="12" y2="17" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/><line x1="9.5" y1="14.5" x2="14.5" y2="14.5" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "home": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" d="m3 9.5 9-7 9 7V20a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><rect x="9.5" y="13" width="5" height="9" rx="1.5" fill="none" stroke="{stroke}" stroke-width="1.5"/></svg>',
            "trash": '<svg viewBox="0 0 24 24"><rect x="5" y="6" width="14" height="15" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><rect x="4" y="3" width="16" height="3.5" rx="1.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="9" y1="10" x2="9" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="12" y1="10" x2="12" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="15" y1="10" x2="15" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "store": '<svg viewBox="0 0 24 24"><rect x="4" y="6" width="16" height="16" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><path d="M8 6V4a4 4 0 0 1 8 0v2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="13" r="2" fill="#ffffff"/></svg>',
            "image": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="8.5" cy="8.5" r="2" fill="#ffffff"/><path d="M21 16l-4.5-4.5a2 2 0 0 0-2.8 0L6 19" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "video": '<svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="12" r="3.5" fill="#ffffff"/><polygon points="11 10.5 14 12 11 13.5" fill="{fill}"/></svg>',
            "terminal": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="4" fill="#0b1526" stroke="{stroke}" stroke-width="1.8"/><polyline points="7 10 10 12 7 14" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="14" x2="16" y2="14" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "package": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="12" y1="4" x2="12" y2="20" stroke="#ffffff" stroke-width="1.5"/><line x1="3" y1="10" x2="21" y2="10" stroke="#ffffff" stroke-width="1.5"/></svg>',
            "settings": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="2"/></svg>',
            "sysman": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="7.5 12.5 10 10 12 12 14.5 9.5 16.5 11.5" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="7.5" y1="15.5" x2="16.5" y2="15.5" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/><circle cx="10" cy="10" r="1" fill="#ffffff"/><circle cx="14.5" cy="9.5" r="1" fill="#ffffff"/></svg>',
            "file_pdf": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#ef4444" stroke="#dc2626" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#dc2626" text-anchor="middle">PDF</text></svg>',
            "file_doc": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#2563eb" stroke="#1d4ed8" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#1d4ed8" text-anchor="middle">DOC</text></svg>',
            "file_sheet": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#10b981" stroke="#059669" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#059669" text-anchor="middle">XLS</text></svg>',
            "file_slide": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#f97316" stroke="#ea580c" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#ea580c" text-anchor="middle">PPT</text></svg>',
            "file_code": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#8b5cf6" stroke="#7c3aed" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="5" font-weight="900" fill="#7c3aed" text-anchor="middle">&lt;/&gt;</text></svg>',
            "file_plus": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="8" y1="8" x2="16" y2="8" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="12" x2="14" y2="12" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="16" x2="11" y2="16" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "file_text": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#334155" stroke="#1e293b" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#1e293b" text-anchor="middle">TXT</text></svg>',
            "file_plain": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1.5"/><rect x="7" y="7" width="10" height="2" rx="1" fill="#ffffff"/><rect x="7" y="11" width="7" height="2" rx="1" fill="#ffffff"/></svg>',
            "notepad": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="8" y1="8" x2="16" y2="8" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="12" x2="16" y2="12" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="16" x2="12" y2="16" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "calculator": '<svg viewBox="0 0 24 24"><rect width="16" height="20" x="4" y="2" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><rect x="6.5" y="4.5" width="11" height="4" rx="1" fill="#ffffff"/><circle cx="8" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="12" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="16" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="8" cy="15" r="1.2" fill="#ffffff"/><circle cx="12" cy="15" r="1.2" fill="#ffffff"/><circle cx="16" cy="15" r="1.2" fill="#ffffff"/><circle cx="8" cy="18.5" r="1.2" fill="#ffffff"/><circle cx="12" cy="18.5" r="1.2" fill="#ffffff"/><circle cx="16" cy="18.5" r="1.2" fill="#ffffff"/></svg>',
            "mail": '<svg viewBox="0 0 24 24"><rect width="20" height="15" x="2" y="4.5" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><path d="M2.5 6.5l8.5 6a1.8 1.8 0 0 0 2 0l8.5-6" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="2.5" y1="17.5" x2="8.5" y2="12" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/><line x1="21.5" y1="17.5" x2="15.5" y2="12" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/></svg>',
            "harddrive": '<svg viewBox="0 0 24 24"><rect x="3" y="3.5" width="18" height="17" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="10" r="4.2" fill="#ffffff"/><circle cx="12" cy="10" r="1.8" fill="{fill}"/><line x1="7" y1="17" x2="12" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><circle cx="16.5" cy="17" r="1.2" fill="#ffffff"/></svg>',
            "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><polyline points="12 6.5 12 12 15.5 13.5" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="1.2" fill="#ffffff"/></svg>',
            "camera": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round" d="M14.5 4.5h-5L7.2 7H4.5A2.5 2.5 0 0 0 2 9.5v8A2.5 2.5 0 0 0 4.5 20h15a2.5 2.5 0 0 0 2.5-2.5v-8A2.5 2.5 0 0 0 19.5 7h-2.7l-2.3-2.5z"/><circle cx="12" cy="13.5" r="4.2" fill="#ffffff" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="13.5" r="2.2" fill="{fill}"/><circle cx="17.5" cy="9.5" r="1.3" fill="#ffffff"/></svg>',
            "archive_manager": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#ffffff" fill-opacity="0.28" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/><line x1="12" y1="7" x2="12" y2="21" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="1.2 1.4" stroke-linecap="round"/><rect x="10.2" y="12" width="3.6" height="4.5" rx="1" fill="#ffffff" stroke="{stroke}" stroke-width="1"/><circle cx="12" cy="14.2" r="0.8" fill="{fill}"/></svg>',
        },
        "vitre-pastel": {
            "folder": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#ffffff" fill-opacity="0.35" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/></svg>',
            "image": '<svg viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="8.5" cy="8.5" r="2" fill="#ffffff"/><path d="M21 16l-4.5-4.5a2 2 0 0 0-2.8 0L6 19" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "video": '<svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="12" r="3.5" fill="#ffffff"/><polygon points="11 10.5 14 12 11 13.5" fill="{fill}"/></svg>',
            "terminal": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><polyline points="7 10 10 12 7 14" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="14" x2="16" y2="14" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "package": '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="12" y1="4" x2="12" y2="20" stroke="#ffffff" stroke-width="1.5"/><line x1="3" y1="10" x2="21" y2="10" stroke="#ffffff" stroke-width="1.5"/></svg>',
            "file_code": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><text x="12" y="15" font-family="sans-serif" font-size="6.5" font-weight="900" fill="#ffffff" text-anchor="middle">&lt;/&gt;</text></svg>',
            "file_plus": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="8" y1="8" x2="16" y2="8" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="12" x2="14" y2="12" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="16" x2="11" y2="16" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "file_pdf": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#fca5a5" stroke="#f87171" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#f87171" text-anchor="middle">PDF</text></svg>',
            "file_doc": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#93c5fd" stroke="#60a5fa" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#60a5fa" text-anchor="middle">DOC</text></svg>',
            "file_sheet": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#6ee7b7" stroke="#34d399" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#34d399" text-anchor="middle">XLS</text></svg>',
            "file_slide": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#fdba74" stroke="#fb923c" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#fb923c" text-anchor="middle">PPT</text></svg>',
            "file_text": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#64748b" stroke="#475569" stroke-width="1.5"/><rect x="5.5" y="10" width="13" height="6.5" rx="1.5" fill="#ffffff"/><text x="12" y="15" font-family="sans-serif" font-size="4.8" font-weight="900" fill="#475569" text-anchor="middle">TXT</text></svg>',
            "sysman": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="7.5 12.5 10 10 12 12 14.5 9.5 16.5 11.5" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="7.5" y1="15.5" x2="16.5" y2="15.5" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/><circle cx="10" cy="10" r="1" fill="#ffffff"/><circle cx="14.5" cy="9.5" r="1" fill="#ffffff"/></svg>',
            "file_plain": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1.5"/></svg>',
            "settings": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3" fill="none" stroke="{stroke}" stroke-width="1.8"/></svg>',
            "home": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" d="m3 9.5 9-7 9 7V20a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><rect x="9.5" y="13" width="5" height="9" rx="1.5" fill="none" stroke="{stroke}" stroke-width="1.5"/></svg>',
            "trash": '<svg viewBox="0 0 24 24"><rect x="5" y="6" width="14" height="15" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><rect x="4" y="3" width="16" height="3.5" rx="1.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><line x1="9" y1="10" x2="9" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="12" y1="10" x2="12" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="15" y1="10" x2="15" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "store": '<svg viewBox="0 0 24 24"><rect x="4" y="6" width="16" height="16" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><path d="M8 6V4a4 4 0 0 1 8 0v2" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="13" r="2" fill="#ffffff"/></svg>',
            "camera": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round" d="M14.5 4.5h-5L7.2 7H4.5A2.5 2.5 0 0 0 2 9.5v8A2.5 2.5 0 0 0 4.5 20h15a2.5 2.5 0 0 0 2.5-2.5v-8A2.5 2.5 0 0 0 19.5 7h-2.7l-2.3-2.5z"/><circle cx="12" cy="13.5" r="4.2" fill="#ffffff" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="13.5" r="2.2" fill="{fill}"/><circle cx="13" cy="12.5" r="0.8" fill="#ffffff"/><circle cx="17.5" cy="9.5" r="1.3" fill="#ffffff"/><rect x="5.5" y="4.8" width="2.6" height="1.8" rx="0.8" fill="#ffffff"/></svg>',
            "notepad": '<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="3.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><rect x="4" y="3" width="16" height="4.5" rx="2" fill="#ffffff" fill-opacity="0.35"/><circle cx="8" cy="5.2" r="1" fill="#ffffff"/><circle cx="12" cy="5.2" r="1" fill="#ffffff"/><circle cx="16" cy="5.2" r="1" fill="#ffffff"/><line x1="8" y1="10.5" x2="16" y2="10.5" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="14" x2="16" y2="14" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="17.5" x2="13" y2="17.5" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "calculator": '<svg viewBox="0 0 24 24"><rect x="4" y="2.5" width="16" height="19" rx="3.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><rect x="7" y="5.5" width="10" height="4" rx="1.5" fill="#ffffff"/><circle cx="8.5" cy="12.5" r="1.3" fill="#ffffff"/><circle cx="12" cy="12.5" r="1.3" fill="#ffffff"/><circle cx="15.5" cy="12.5" r="1.3" fill="#ffffff"/><circle cx="8.5" cy="15.5" r="1.3" fill="#ffffff"/><circle cx="12" cy="15.5" r="1.3" fill="#ffffff"/><circle cx="15.5" cy="15.5" r="1.3" fill="#ffffff"/><circle cx="8.5" cy="18.5" r="1.3" fill="#ffffff"/><circle cx="12" cy="18.5" r="1.3" fill="#ffffff"/><rect x="14.2" y="17.2" width="2.6" height="2.6" rx="1.3" fill="#ffffff"/></svg>',
            "mail": '<svg viewBox="0 0 24 24"><rect x="3" y="4.5" width="18" height="15" rx="3.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><path d="M3.5 7.5l7.5 5.5a1.8 1.8 0 0 0 2 0l7.5-5.5" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="3.5" y1="17.5" x2="8.5" y2="12.5" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/><line x1="20.5" y1="17.5" x2="15.5" y2="12.5" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/><circle cx="12" cy="12" r="1.4" fill="#ffffff"/></svg>',
            "harddrive": '<svg viewBox="0 0 24 24"><rect x="4" y="3.5" width="16" height="17" rx="3.5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="10" r="4.2" fill="#ffffff" stroke="{stroke}" stroke-width="1.4"/><circle cx="12" cy="10" r="1.6" fill="{fill}"/><path d="M12 10l3.2 3.2" stroke="{stroke}" stroke-width="1.3" stroke-linecap="round"/><line x1="8" y1="17" x2="12" y2="17" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><circle cx="15.5" cy="17" r="1.1" fill="#ffffff"/></svg>',
            "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/><circle cx="12" cy="12" r="1.5" fill="#ffffff"/><polyline points="12 6.5 12 12 15.5 13.5" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="4.5" r="0.9" fill="#ffffff"/><circle cx="19.5" cy="12" r="0.9" fill="#ffffff"/><circle cx="12" cy="19.5" r="0.9" fill="#ffffff"/><circle cx="4.5" cy="12" r="0.9" fill="#ffffff"/></svg>',
            "archive_manager": '<svg viewBox="0 0 24 24"><path fill="{fill}" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#ffffff" fill-opacity="0.32" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/><line x1="12" y1="7" x2="12" y2="21" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="1.2 1.4" stroke-linecap="round"/><rect x="10.2" y="12" width="3.6" height="4.5" rx="1" fill="#ffffff" stroke="{stroke}" stroke-width="1"/><circle cx="12" cy="14.2" r="0.8" fill="{fill}"/></svg>',
        },
        "system:Adwaita": {
            "folder": '<svg viewBox="0 0 24 24"><path fill="#3584e4" d="M2 5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8.1v9.4a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V5.5z"/><path fill="#62a0ea" d="M2 9h20v8.5a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V9z"/></svg>',
            "folder_plus": '<svg viewBox="0 0 24 24"><path fill="#3584e4" d="M2 5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8.1v9.4a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V5.5z"/><path fill="#62a0ea" d="M2 9h20v8.5a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V9z"/><line x1="12" y1="12" x2="12" y2="16" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/><line x1="10" y1="14" x2="14" y2="14" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "home": '<svg viewBox="0 0 24 24"><path fill="#3584e4" d="M2 5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8.1v9.4a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V5.5z"/><path fill="#62a0ea" d="M2 9h20v8.5a3.5 3.5 0 0 1-3.5 3.5H5.5A3.5 3.5 0 0 1 2 17.5V9z"/><polygon points="12 11 7 15 8.5 15 8.5 19 11 19 11 16 13 16 13 19 15.5 19 15.5 15 17 15" fill="#ffffff"/></svg>',
            "trash": '<svg viewBox="0 0 24 24"><rect x="5" y="6" width="14" height="15" rx="2" fill="#77767b"/><rect x="4" y="3.5" width="16" height="3" rx="1.5" fill="#9a9996"/><line x1="9" y1="9" x2="9" y2="18" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="12" y1="9" x2="12" y2="18" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/><line x1="15" y1="9" x2="15" y2="18" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "terminal": '<svg viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="18" rx="3.5" fill="#241f31" stroke="#3d3846" stroke-width="1.5"/><rect x="2" y="3" width="20" height="4" rx="1.5" fill="#3d3846"/><polyline points="5 12 9 15 5 18" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="11" y1="18" x2="17" y2="18" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
            "settings": '<svg viewBox="0 0 24 24"><path fill="none" stroke="#77767b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3" fill="none" stroke="#77767b" stroke-width="2"/></svg>',
            "image": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="3" fill="#62a0ea" stroke="#1c71d8" stroke-width="1.5"/><polygon points="3 18 8 12 13 17 17 13 21 17 21 21 3 21" fill="#26a269"/><circle cx="8" cy="8" r="2" fill="#f6d32d"/></svg>',
            "video": '<svg viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="3" fill="#62a0ea" stroke="#1c71d8" stroke-width="1.5"/><polygon points="10 8 16 12 10 16" fill="#ffffff"/></svg>',
            "package": '<svg viewBox="0 0 24 24"><path fill="#e66100" stroke="#c64600" stroke-width="1.5" d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/><line x1="12" y1="7" x2="12" y2="22" stroke="#ffffff" stroke-width="1.5"/></svg>',
            "file_pdf": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#e01b24"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">PDF</text></svg>',
            "file_doc": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#1c71d8"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">DOC</text></svg>',
            "file_sheet": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#26a269"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">XLS</text></svg>',
            "file_slide": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#e66100"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">PPT</text></svg>',
            "file_code": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#9141ac"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">&lt;/&gt;</text></svg>',
            "file_text": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><rect x="4" y="9" width="16" height="7" rx="1" fill="#4a4a49"/><text x="12" y="14.3" font-family="sans-serif" font-size="5" font-weight="bold" fill="#ffffff" text-anchor="middle">TXT</text></svg>',
            "sysman": '<svg viewBox="0 0 24 24"><path fill="#3584e4" stroke="#1c71d8" stroke-width="1.5" d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="7.5 12.5 10 10 12 12 14.5 9.5 16.5 11.5" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="7.5" y1="15.5" x2="16.5" y2="15.5" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/></svg>',
            "file_plain": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/></svg>',
            "file_plus": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><line x1="12" y1="12" x2="12" y2="17" stroke="#3584e4" stroke-width="1.8" stroke-linecap="round"/><line x1="9.5" y1="14.5" x2="14.5" y2="14.5" stroke="#3584e4" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "store": '<svg viewBox="0 0 24 24"><path fill="#3584e4" d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><line x1="3" y1="6" x2="21" y2="6" stroke="#ffffff" stroke-width="2"/><path fill="none" stroke="#ffffff" stroke-width="2" d="M16 10a4 4 0 0 1-8 0"/></svg>',
            "notepad": '<svg viewBox="0 0 24 24"><path fill="#f6f5f4" stroke="#deddda" stroke-width="1.5" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8" fill="#deddda"/><line x1="8" y1="12" x2="16" y2="12" stroke="#3584e4" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="16" x2="13" y2="16" stroke="#3584e4" stroke-width="1.8" stroke-linecap="round"/></svg>',
            "calculator": '<svg viewBox="0 0 24 24"><rect width="16" height="20" x="4" y="2" rx="3" fill="#3584e4" stroke="#1c71d8" stroke-width="1.5"/><rect x="6.5" y="4.5" width="11" height="4" rx="1" fill="#f6f5f4"/><circle cx="8" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="12" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="16" cy="11.5" r="1.2" fill="#ffffff"/><circle cx="8" cy="15" r="1.2" fill="#ffffff"/><circle cx="12" cy="15" r="1.2" fill="#ffffff"/><circle cx="16" cy="15" r="1.2" fill="#ffffff"/><circle cx="8" cy="18.5" r="1.2" fill="#ffffff"/><circle cx="12" cy="18.5" r="1.2" fill="#ffffff"/><circle cx="16" cy="18.5" r="1.2" fill="#ffffff"/></svg>',
            "mail": '<svg viewBox="0 0 24 24"><rect width="20" height="15" x="2" y="4.5" rx="3" fill="#3584e4" stroke="#1c71d8" stroke-width="1.5"/><path d="M2.5 6.5l8.5 6a1.8 1.8 0 0 0 2 0l8.5-6" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "harddrive": '<svg viewBox="0 0 24 24"><rect x="3" y="3.5" width="18" height="17" rx="3" fill="#77767b" stroke="#5e5c64" stroke-width="1.5"/><circle cx="12" cy="10" r="4.2" fill="#ffffff"/><circle cx="12" cy="10" r="1.8" fill="#77767b"/><line x1="7" y1="17" x2="12" y2="17" stroke="#3584e4" stroke-width="1.8" stroke-linecap="round"/><circle cx="16.5" cy="17" r="1.2" fill="#3584e4"/></svg>',
            "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="#f6f5f4" stroke="#deddda" stroke-width="1.5"/><polyline points="12 6.5 12 12 15.5 13.5" fill="none" stroke="#3584e4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="12" r="1.2" fill="#3584e4"/></svg>',
            "camera": '<svg viewBox="0 0 24 24"><path fill="#77767b" stroke="#5e5c64" stroke-width="1.5" stroke-linejoin="round" d="M14.5 4.5h-5L7.2 7H4.5A2.5 2.5 0 0 0 2 9.5v8A2.5 2.5 0 0 0 4.5 20h15a2.5 2.5 0 0 0 2.5-2.5v-8A2.5 2.5 0 0 0 19.5 7h-2.7l-2.3-2.5z"/><circle cx="12" cy="13.5" r="4.2" fill="#ffffff" stroke="#5e5c64" stroke-width="1.5"/><circle cx="12" cy="13.5" r="2.2" fill="#3584e4"/><circle cx="17.5" cy="9.5" r="1.3" fill="#ffffff"/></svg>',
            "archive_manager": '<svg viewBox="0 0 24 24"><path fill="#e66100" stroke="#c64600" stroke-width="1.5" stroke-linejoin="round" d="M22 19a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19V5.5A2.5 2.5 0 0 1 4.5 3h4.8a2 2 0 0 1 1.4.6l1.8 2H19.5A2.5 2.5 0 0 1 22 8z"/><path fill="#f6d32d" fill-opacity="0.3" d="M2 10h20v9a2.5 2.5 0 0 1-2.5 2.5H4.5A2.5 2.5 0 0 1 2 19z"/><line x1="12" y1="7" x2="12" y2="21" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="1.2 1.4" stroke-linecap="round"/><rect x="10.2" y="12" width="3.6" height="4.5" rx="1" fill="#ffffff" stroke="#c64600" stroke-width="1"/><circle cx="12" cy="14.2" r="0.8" fill="#e66100"/></svg>',
        }
    }

    @classmethod
    def get_theme(cls) -> str:
        """Returns the currently active icon theme ID."""
        return cls._current_theme

    @classmethod
    def get_theme_data(cls, theme_id: str = None) -> dict:
        """Returns metadata dictionary for a given icon theme."""
        tid = theme_id or cls._current_theme
        if tid in cls.VITRE_THEMES:
            return cls.VITRE_THEMES[tid]
        if tid.startswith("system:"):
            raw = tid.replace("system:", "")
            is_adwaita = "adwaita" in raw.lower()
            colors = cls.SYSTEM_THEME_COLORS.get(raw, {})
            if not colors and is_adwaita:
                colors = cls.SYSTEM_THEME_COLORS.get("Adwaita", {})
            return {
                "id": tid,
                "name": f"{raw} (System)",
                "raw_name": raw,
                "clean_name": raw,
                "description": f"Linux XDG icon theme: {raw}",
                "accent": "#3584e4" if is_adwaita else "#38bdf8",
                "badge": "System",
                "colors": colors
            }
        return cls.VITRE_THEMES["vitre-default"]

    @classmethod
    def get_available_themes(cls) -> List[dict]:
        """Returns list of all available icon themes (Vitre packs + system themes)."""
        themes = list(cls.VITRE_THEMES.values())
        sys_themes = get_installed_system_icon_themes()
        for st in sys_themes:
            raw = st.get("clean_name") or st.get("raw_id", st["name"].replace(" (Sistem)", "").replace(" (System)", ""))
            colors = cls.SYSTEM_THEME_COLORS.get(raw, {})
            if not colors and "adwaita" in raw.lower():
                colors = cls.SYSTEM_THEME_COLORS.get("Adwaita", {})
            themes.append({
                "id": st["id"],
                "name": f"{raw} (System)",
                "raw_name": raw,
                "clean_name": raw,
                "description": st.get("comment", f"System icon theme: {raw}"),
                "accent": "#3584e4" if "adwaita" in raw.lower() else "#38bdf8",
                "badge": "System",
                "colors": colors
            })
        return themes

    @classmethod
    def set_theme(cls, theme_id: str) -> None:
        """
        Activates an icon theme, applies QIcon theme if system, saves to config,
        and broadcasts icon_theme_changed on event bus for live UI reactivity.
        """
        if not theme_id or theme_id == cls._current_theme:
            return
        cls._current_theme = theme_id
        # Tema değişince renkler değişir — ikon önbelleğini temizle.
        try:
            cls._pixmap_cache.clear()
        except Exception:
            pass

        # Update Qt XDG icon theme name if system theme
        if theme_id.startswith("system:"):
            raw_id = theme_id.replace("system:", "")
            QIcon.setThemeName(raw_id)
        else:
            QIcon.setThemeName("hicolor")

        # Persist to config
        try:
            from src.vitre_shell.core.config import config
            config.set("theme.iconTheme", theme_id)
        except Exception:
            pass

        # Broadcast live reactivity
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("icon_theme_changed", theme_id)
        except Exception:
            pass

    @classmethod
    def get_theme_color(cls, icon_name: str, fallback: str = "#38bdf8") -> str:
        """Returns theme-specific color for standard icon categories."""
        norm = cls.ALIASES.get(icon_name.lower(), icon_name.lower())
        tid = cls._current_theme
        if tid in cls.VITRE_THEMES:
            colors = cls.VITRE_THEMES[tid].get("colors", {})
            if norm in colors:
                return colors[norm]
        elif tid.startswith("system:"):
            raw = tid.replace("system:", "")
            colors = cls.SYSTEM_THEME_COLORS.get(raw, {})
            if not colors and "adwaita" in raw.lower():
                colors = cls.SYSTEM_THEME_COLORS.get("Adwaita", {})
            if norm in colors:
                return colors[norm]
        return fallback

    @classmethod
    def _parse_color_and_opacity(cls, color: str) -> tuple:
        """Parses hex, rgb, or rgba color into a standard hex string and an alpha opacity float (0.0 - 1.0)."""
        if not color or not isinstance(color, str):
            return "#ffffff", 1.0
        c_str = color.strip()
        if c_str.startswith("#"):
            if len(c_str) == 9:  # #rrggbbaa
                try:
                    r = int(c_str[1:3], 16)
                    g = int(c_str[3:5], 16)
                    b = int(c_str[5:7], 16)
                    a = int(c_str[7:9], 16) / 255.0
                    return f"#{r:02x}{g:02x}{b:02x}", a
                except Exception:
                    pass
            return c_str, 1.0
        if c_str.startswith("rgba"):
            try:
                inner = c_str[c_str.find("(") + 1 : c_str.find(")")].split(",")
                r = max(0, min(255, int(float(inner[0].strip()))))
                g = max(0, min(255, int(float(inner[1].strip()))))
                b = max(0, min(255, int(float(inner[2].strip()))))
                a = max(0.0, min(1.0, float(inner[3].strip()))) if len(inner) > 3 else 1.0
                return f"#{r:02x}{g:02x}{b:02x}", a
            except Exception:
                return "#ffffff", 1.0
        if c_str.startswith("rgb"):
            try:
                inner = c_str[c_str.find("(") + 1 : c_str.find(")")].split(",")
                r = max(0, min(255, int(float(inner[0].strip()))))
                g = max(0, min(255, int(float(inner[1].strip()))))
                b = max(0, min(255, int(float(inner[2].strip()))))
                return f"#{r:02x}{g:02x}{b:02x}", 1.0
            except Exception:
                return "#ffffff", 1.0
        qc = QColor(c_str)
        if qc.isValid():
            return qc.name(), qc.alphaF()
        return "#ffffff", 1.0

    @classmethod
    def _normalize_svg_color(cls, color: str) -> str:
        """Converts rgba/rgb or invalid CSS colors to valid SVG hex color string."""
        hex_col, _ = cls._parse_color_and_opacity(color)
        return hex_col

    @classmethod
    def _is_emoji(cls, s: str) -> bool:
        """Heuristic to detect if a string is an emoji or single Unicode symbol."""
        if not s or not isinstance(s, str):
            return False
        # If it's a known SVG name or alias, it's not an emoji
        clean_key = s.lower().strip()
        if clean_key in cls.SVGS or clean_key in cls.ALIASES:
            return False
        # Check character code ranges (Emojis, Dingbats, Geometric Shapes, Symbols)
        for ch in s:
            code = ord(ch)
            if (
                0x1F000 <= code <= 0x1FFFF or  # Supplemental Symbols and Pictographs
                0x2600 <= code <= 0x27BF or    # Miscellaneous Symbols & Dingbats
                0x2300 <= code <= 0x23FF or    # Miscellaneous Technical
                0x2B50 <= code <= 0x2BFF or    # Misc symbols
                0x200D == code or              # Zero width joiner
                0xFE0E <= code <= 0xFE0F or    # Variation selector
                0x25A0 <= code <= 0x25FF       # Geometric shapes (□, ◫, etc.)
            ):
                return True
        return False

    @classmethod
    def _vendor_file_candidates(cls, icon_key: str) -> list:
        """Returns candidate Path list for vendor logo file override."""
        key = icon_key.lower().strip()
        # Map icon alias → canonical
        norm = cls.ALIASES.get(key, key)
        # Determine vendor
        if norm in ("gpu_nvidia", "gpu-nvidia", "nvidia"):
            bases = ["nvidia.png", "nvidia.jpg", "nvidia.jpeg", "nvidia.ico", "nvidia.svg", "nvidia.webp"]
        elif norm in ("gpu_intel", "gpu-intel", "intel", "intel-gpu"):
            bases = ["intel.png", "intel.jpg", "intel.jpeg", "intel.ico", "intel.svg", "intel.webp"]
        elif norm in ("gpu_amd", "gpu-amd", "amd", "amd-gpu"):
            bases = ["amd.ico", "amd.png", "amd.jpg", "amd.jpeg", "amd.svg", "amd.webp"]
        else:
            return []
        cands: list = []
        # 0) src/vitre_drivers/icons
        try:
            ui_dir = Path(__file__).resolve().parent  # .../src/vitre_ui
            src_dir = ui_dir.parent  # .../src
            drivers_icons = src_dir / "vitre_drivers" / "icons"
            for b in bases:
                cands.append(drivers_icons / b)
                cands.append(drivers_icons / b.capitalize())
            # Kurulu sistem yolu: /usr/lib/artan/src/vitre_drivers/icons
            for sys_base in [Path("/usr/lib/artan/src/vitre_drivers/icons"), Path("/usr/lib/vitre/src/vitre_drivers/icons")]:
                for b in bases:
                    cands.append(sys_base / b)
        except Exception:
            pass
        # Deduplicate preserving order
        seen = set()
        uniq = []
        for p in cands:
            s = str(p).lower()
            if s not in seen:
                seen.add(s)
                uniq.append(p)
        return uniq

    @classmethod
    def _vendor_file_for_icon(cls, name_or_source: str, size: int) -> 'QPixmap | None':
        """Harici vendor dosyası varsa (örn. /nvidia.png) ölçeklenmiş pixmap döndürür, yoksa None."""
        if not isinstance(name_or_source, str) or not name_or_source.strip():
            return None
        key = name_or_source.strip().lower()
        norm = cls.ALIASES.get(key, key)
        if norm not in ("gpu_nvidia", "gpu_intel", "gpu_amd", "nvidia", "intel", "amd", "gpu-nvidia", "gpu-intel", "gpu-amd"):
            return None
        # Dosya adayı ara
        for p in cls._vendor_file_candidates(norm):
            try:
                if p.exists() and p.is_file():
                    # ICO için QIcon, PNG/JPG için QPixmap
                    suffix = p.suffix.lower()
                    if suffix == ".ico":
                        icon = QIcon(str(p))
                        if not icon.isNull():
                            pm = icon.pixmap(size, size)
                            if not pm.isNull():
                                # ICO içinde birden fazla boyut olabilir; istenen boyuta ölçekle
                                if pm.width() != size or pm.height() != size:
                                    pm = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                                return pm
                    elif suffix == ".svg" and HAS_SVG:
                        renderer = QSvgRenderer(str(p))
                        pixmap = QPixmap(size, size)
                        pixmap.fill(Qt.transparent)
                        painter = QPainter(pixmap)
                        painter.setRenderHint(QPainter.Antialiasing)
                        renderer.render(painter)
                        painter.end()
                        return pixmap
                    else:
                        pm = QPixmap(str(p))
                        if not pm.isNull():
                            return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            except Exception:
                continue
        return None

    @classmethod
    def pixmap(cls, name_or_source: Union[str, QPixmap, QIcon], color: str = "#ffffff", size: int = 16, fixed: bool = False) -> QPixmap:
        """Önbellekli ikon çözümleyici (aynı (kaynak, renk, boyut, tema) aynı pikseli döner)."""
        if isinstance(name_or_source, str) and name_or_source.strip():
            try:
                key = (
                    name_or_source.strip().lower(),
                    str(color),
                    int(size),
                    bool(fixed),
                    cls._current_theme,
                )
                hit = cls._pixmap_cache.get(key)
                if hit is not None and not hit.isNull():
                    # Basit LRU: isabeti tazele
                    try:
                        del cls._pixmap_cache[key]
                    except KeyError:
                        pass
                    cls._pixmap_cache[key] = hit
                    return hit
                pm = cls._render_pixmap(name_or_source, color, size, fixed=fixed)
                if pm is not None and not pm.isNull():
                    cls._pixmap_cache[key] = pm
                    while len(cls._pixmap_cache) > cls._PIXMAP_CACHE_MAX:
                        try:
                            cls._pixmap_cache.pop(next(iter(cls._pixmap_cache)))
                        except Exception:
                            break
                return pm
            except Exception:
                pass
        return cls._render_pixmap(name_or_source, color, size, fixed=fixed)

    @classmethod
    def _render_pixmap(cls, name_or_source: Union[str, QPixmap, QIcon], color: str = "#ffffff", size: int = 16, fixed: bool = False) -> QPixmap:
        """
        Universal pixmap resolver.
        Accepts:
          - SVG icon name (e.g. 'terminal', 'settings', 'search')
          - Emoji text (e.g. '💻', '⚙️', '🔍', '⚡')
          - File path (e.g. '/path/to/icon.png', '.svg', '.webp')
          - Raw SVG string (starts with '<svg')
          - QIcon or QPixmap object
        If fixed=True, directly uses fixed Vitre SVG vector from SVGS without
        overriding from system icon themes or category colors.
        """
        if isinstance(name_or_source, QPixmap):
            if name_or_source.isNull():
                return cls._create_fallback_pixmap(size, color)
            return name_or_source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        if isinstance(name_or_source, QIcon):
            return name_or_source.pixmap(size, size)

        if not isinstance(name_or_source, str) or not name_or_source.strip():
            return cls._create_fallback_pixmap(size, color)

        source = name_or_source.strip()
        svg_color, svg_alpha = cls._parse_color_and_opacity(color)

        # 0b. Vendor file override: /nvidia.png /intel.png /amd.ico → dosya öncelikli
        # Kullanıcı "/nvidia.png" gibi mutlak yollarla harici logo sağlamak isterse,
        # SVG yerine doğrudan dosya pixmap’i döndürülür (dosya yoksa SVG fallback).
        try:
            _vendor_file = cls._vendor_file_for_icon(source, size)
            if _vendor_file is not None and not _vendor_file.isNull():
                return _vendor_file
        except Exception:
            pass

        # Fast fixed SVG lookup (bypasses system themes, candidate themes, and category colors)
        if fixed:
            source_clean = source.lower()
            source_alt = source_clean.replace("-", "_") if "-" in source_clean else source_clean.replace("_", "-")
            raw_fixed = (
                cls.SVGS.get(source_clean)
                or cls.SVGS.get(source_alt)
                or cls.SVGS.get(cls.ALIASES.get(source_clean, ""))
                or cls.SVGS.get(cls.ALIASES.get(source_alt, ""))
            )
            if HAS_SVG and raw_fixed:
                svg_content = raw_fixed.replace("{fill}", svg_color).replace("{stroke}", svg_color).encode("utf-8")
                renderer = QSvgRenderer(svg_content)
                pixmap = QPixmap(size, size)
                pixmap.fill(Qt.transparent)
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.Antialiasing)
                if svg_alpha < 1.0:
                    painter.setOpacity(svg_alpha)
                renderer.render(painter)
                painter.end()
                return pixmap

        # 1. Raw SVG string passed directly
        if source.startswith("<svg") and HAS_SVG:
            svg_content = source.replace("{fill}", svg_color).replace("{stroke}", svg_color).encode("utf-8")
            renderer = QSvgRenderer(svg_content)
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()
            return pixmap

        # 2. Check File Path (png, svg, jpg, ico, webp, bmp)
        is_file_like = (
            source.startswith("/") or source.startswith("./") or source.startswith("../")
            or (len(source) > 2 and source[1] == ":" and source[2] in ("\\", "/"))
            or source.lower().endswith((".png", ".svg", ".jpg", ".jpeg", ".ico", ".webp", ".bmp"))
        )
        if is_file_like:
            p = Path(source)
            if p.exists() and p.is_file():
                if source.lower().endswith(".svg") and HAS_SVG:
                    renderer = QSvgRenderer(str(p))
                    pixmap = QPixmap(size, size)
                    pixmap.fill(Qt.transparent)
                    painter = QPainter(pixmap)
                    painter.setRenderHint(QPainter.Antialiasing)
                    renderer.render(painter)
                    painter.end()
                    return pixmap
                else:
                    pm = QPixmap(str(p))
                    if not pm.isNull():
                        return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        # 0. For third-party and installed desktop applications, check system icon theme directly
        if source.lower() not in cls.SVGS and not fixed:
            if QIcon.hasThemeIcon(source):
                ic = QIcon.fromTheme(source)
                pm = ic.pixmap(size, size)
                if not pm.isNull():
                    return pm

        # 0b. Check system icon theme first if system theme active
        if cls._current_theme.startswith("system:"):
            norm_name = cls.ALIASES.get(source.lower(), source.lower())
            candidates = cls.SYSTEM_ICON_CANDIDATES.get(norm_name, [norm_name, source])
            for cand in candidates:
                if QIcon.hasThemeIcon(cand):
                    ic = QIcon.fromTheme(cand)
                    pm = ic.pixmap(size, size)
                    if not pm.isNull():
                        if pm.width() == size and pm.height() == size:
                            return pm
                        res = QPixmap(size, size)
                        res.fill(Qt.transparent)
                        scaled = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        painter = QPainter(res)
                        painter.setRenderHint(QPainter.Antialiasing)
                        painter.setRenderHint(QPainter.SmoothPixmapTransform)
                        x = (size - scaled.width()) // 2
                        y = (size - scaled.height()) // 2
                        painter.drawPixmap(x, y, scaled)
                        painter.end()
                        return res

            # Fallback for system theme: check THEME_SVGS (e.g. system:Adwaita)
            theme_svgs = cls.THEME_SVGS.get(cls._current_theme, {})
            raw_svg = theme_svgs.get(norm_name) or theme_svgs.get(source.lower())
            if not raw_svg and "adwaita" in cls._current_theme.lower():
                raw_svg = cls.THEME_SVGS.get("system:Adwaita", {}).get(norm_name)
            if HAS_SVG and raw_svg:
                theme_col = cls.get_theme_color(norm_name, "#3584e4")
                effective_color = cls._normalize_svg_color(theme_col)
                svg_content = raw_svg.replace("{fill}", effective_color).replace("{stroke}", effective_color).encode("utf-8")
                renderer = QSvgRenderer(svg_content)
                pixmap = QPixmap(size, size)
                pixmap.fill(Qt.transparent)
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.Antialiasing)
                renderer.render(painter)
                painter.end()
                return pixmap

        # 3. Known SVG Icon Name or Alias with theme-specific SVGs and colors
        source_clean = source.lower()
        source_alt = source_clean.replace("-", "_") if "-" in source_clean else source_clean.replace("_", "-")
        norm_name = (
            cls.ALIASES.get(source_clean)
            or cls.ALIASES.get(source_alt)
            or (source_clean if source_clean in cls.SVGS else None)
            or (source_alt if source_alt in cls.SVGS else None)
            or source_clean
        )

        effective_color = svg_color
        # System control indicators must never be overridden with category colors
        is_control_icon = norm_name in (
            "volume_high", "volume_medium", "volume_low", "volume_mute",
            "wifi", "wifi_high", "wifi_medium", "wifi_low", "wifi_off",
            "bluetooth", "bluetooth_off", "battery",
            "sun", "moon", "power", "airplane", "dark_mode",
            "play", "pause", "stop", "backward", "forward",
            "skip_back", "skip_forward", "repeat", "history", "clock"
        )
        if not is_control_icon and (color is None or color in ("#ffffff", "#38bdf8", "#0284c7")):
            theme_col = cls.get_theme_color(norm_name, None)
            if theme_col:
                effective_color = cls._normalize_svg_color(theme_col)

        theme_svgs = cls.THEME_SVGS.get(cls._current_theme, {})
        norm_alt = norm_name.replace("-", "_") if "-" in norm_name else norm_name.replace("_", "-")
        raw_svg = (
            theme_svgs.get(norm_name)
            or theme_svgs.get(norm_alt)
            or cls.SVGS.get(norm_name)
            or cls.SVGS.get(norm_alt)
        )
        if HAS_SVG and raw_svg:
            svg_content = raw_svg.replace("{fill}", effective_color).replace("{stroke}", effective_color).encode("utf-8")
            renderer = QSvgRenderer(svg_content)
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            if svg_alpha < 1.0:
                painter.setOpacity(svg_alpha)
            renderer.render(painter)
            painter.end()
            return pixmap

        # 4. Emoji or Unicode Symbol Rendering
        if cls._is_emoji(source) or (len(source) <= 4 and not source.isalnum()):
            return cls._render_emoji(source, size, effective_color)

        # 5. XDG System Icon Theme Lookup
        if QIcon.hasThemeIcon(source):
            ic = QIcon.fromTheme(source)
            pm = ic.pixmap(size, size)
            if not pm.isNull():
                return pm

        # 6. Fallback Vector Drawing
        return cls._draw_vector_fallback(norm_name, size, effective_color)

    @classmethod
    def icon(cls, name_or_source: Union[str, QPixmap, QIcon], color: str = "#ffffff", size: int = 16, fixed: bool = False, disabled_color: Optional[str] = None) -> QIcon:
        """Returns a QIcon wrapping the resolved pixmap with distinct normal and disabled states."""
        pm = cls.pixmap(name_or_source, color, size, fixed=fixed)
        qic = QIcon(pm)
        if not disabled_color:
            try:
                qc = QColor(color)
                if qc.isValid():
                    lum = 0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()
                    if lum <= 140:
                        disabled_color = "rgba(15, 23, 42, 0.35)"
                    else:
                        disabled_color = "rgba(255, 255, 255, 0.28)"
                else:
                    disabled_color = "rgba(255, 255, 255, 0.28)"
            except Exception:
                disabled_color = "rgba(255, 255, 255, 0.28)"
        dis_pm = cls.pixmap(name_or_source, disabled_color, size, fixed=True)
        qic.addPixmap(dis_pm, QIcon.Disabled)
        return qic

    @classmethod
    def fixed_pixmap(cls, name_or_source: Union[str, QPixmap, QIcon], color: str = "#ffffff", size: int = 16) -> QPixmap:
        """Returns a fixed Vitre SVG pixmap with exact specified color."""
        return cls.pixmap(name_or_source, color, size, fixed=True)

    @classmethod
    def fixed_icon(cls, name_or_source: Union[str, QPixmap, QIcon], color: str = "#ffffff", size: int = 16, disabled_color: Optional[str] = None) -> QIcon:
        """Returns a fixed Vitre SVG icon with exact specified color."""
        return cls.icon(name_or_source, color, size, fixed=True, disabled_color=disabled_color)

    @classmethod
    def _render_emoji(cls, emoji_text: str, size: int, color: str = "#ffffff") -> QPixmap:
        """Renders emoji / Unicode characters into a sharp QPixmap."""
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        font = QFont()
        font.setFamilies([
            "Segoe UI Emoji", "Noto Color Emoji", "Apple Color Emoji",
            "Twitter Color Emoji", "Segoe UI Symbol", "Inter", "sans-serif"
        ])
        # Use 75% of container size to prevent clipping
        font.setPixelSize(max(8, int(size * 0.75)))
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, emoji_text)
        p.end()
        return pixmap

    @classmethod
    def _draw_vector_fallback(cls, name: str, size: int, color: str) -> QPixmap:
        """Pure QPainterPath vector fallback when SVG is unavailable."""
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = QColor(color)
        scale = size / 24.0

        name = (name or "").lower().replace("-", "_")

        if name in ("artan", "vitre"):
            p.setPen(Qt.NoPen)
            # 1. Left wing base
            p_left = QPolygonF([
                QPointF(8.623 * scale, 6.247 * scale),
                QPointF(2.849 * scale, 13.507 * scale),
                QPointF(2.849 * scale, 22.0 * scale),
                QPointF(12.0 * scale, 10.493 * scale)
            ])
            p.setBrush(QBrush(c))
            p.drawPolygon(p_left)
            # 1b. Left wing shade overlay
            p.setBrush(QBrush(QColor(0, 0, 0, int(255 * 0.37))))
            p.drawPolygon(p_left)

            # 2. Shadow fold zone
            p_shadow = QPolygonF([
                QPointF(7.983 * scale, 7.052 * scale),
                QPointF(9.4 * scale, 5.27 * scale),
                QPointF(12.8 * scale, 9.54 * scale),
                QPointF(11.36 * scale, 11.299 * scale)
            ])
            p.setBrush(QBrush(QColor(0, 0, 0, int(255 * 0.30))))
            p.drawPolygon(p_shadow)

            # 3. Right wing (front ribbon on top)
            p_right = QPolygonF([
                QPointF(12.0 * scale, 2.0 * scale),
                QPointF(21.151 * scale, 13.507 * scale),
                QPointF(21.151 * scale, 22.0 * scale),
                QPointF(12.0 * scale, 10.493 * scale),
                QPointF(8.623 * scale, 6.247 * scale)
            ])
            p.setBrush(QBrush(c))
            p.drawPolygon(p_right)
        elif name == "home":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(3 * scale, 9 * scale), QPointF(12 * scale, 2 * scale))
            p.drawLine(QPointF(12 * scale, 2 * scale), QPointF(21 * scale, 9 * scale))
            p.drawRect(QRectF(5 * scale, 9 * scale), 14 * scale, 13 * scale)
        elif name == "terminal":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(4 * scale, 17 * scale), QPointF(10 * scale, 11 * scale), QPointF(4 * scale, 5 * scale)])
            p.drawLine(QPointF(12 * scale, 19 * scale), QPointF(20 * scale, 19 * scale))
        elif name == "settings":
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(9 * scale, 9 * scale, 6 * scale, 6 * scale))
            p.drawEllipse(QRectF(5.5 * scale, 5.5 * scale, 13 * scale, 13 * scale))
        elif name in ("window_close", "close"):
            p.setPen(QPen(c, 2.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(6.5 * scale, 6.5 * scale), QPointF(17.5 * scale, 17.5 * scale))
            p.drawLine(QPointF(17.5 * scale, 6.5 * scale), QPointF(6.5 * scale, 17.5 * scale))
        elif name in ("window_minimize", "min"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(5 * scale, 14 * scale), QPointF(19 * scale, 14 * scale))
        elif name in ("window_maximize", "max"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(5 * scale, 5 * scale, 14 * scale, 14 * scale), 2 * scale, 2 * scale)
        elif name in ("window_restore", "restore"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(9 * scale, 5 * scale, 10 * scale, 10 * scale), 1.5 * scale, 1.5 * scale)
            p.drawPolyline([QPointF(5 * scale, 9 * scale), QPointF(5 * scale, 19 * scale), QPointF(15 * scale, 19 * scale)])
        elif name in ("plus", "add"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(12 * scale, 5 * scale), QPointF(12 * scale, 19 * scale))
            p.drawLine(QPointF(5 * scale, 12 * scale), QPointF(19 * scale, 12 * scale))
        elif name == "split_horizontal":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(3 * scale, 3 * scale, 18 * scale, 18 * scale), 2 * scale, 2 * scale)
            p.drawLine(QPointF(12 * scale, 3 * scale), QPointF(12 * scale, 21 * scale))
        elif name == "split_vertical":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(3 * scale, 3 * scale, 18 * scale, 18 * scale), 2 * scale, 2 * scale)
            p.drawLine(QPointF(3 * scale, 12 * scale), QPointF(21 * scale, 12 * scale))
        elif name == "eye":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(9 * scale, 9 * scale), 6 * scale, 6 * scale)
            p.drawArc(QRectF(2 * scale, 6 * scale), 20 * scale, 12 * scale, 30 * 16, 120 * 16)
            p.drawArc(QRectF(2 * scale, 6 * scale), 20 * scale, 12 * scale, 210 * 16, 120 * 16)
        elif name == "eye_off":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(9 * scale, 9 * scale), 6 * scale, 6 * scale)
            p.drawLine(QPointF(3 * scale, 3 * scale), QPointF(21 * scale, 21 * scale))
        elif name == "caps_lock":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(6 * scale, 13 * scale), QPointF(12 * scale, 7 * scale), QPointF(18 * scale, 13 * scale)])
            p.setBrush(QBrush(c))
            p.drawRoundedRect(QRectF(6 * scale, 16 * scale), 12 * scale, 3 * scale, 1 * scale, 1 * scale)
        elif name == "chevron_left":
            p.setPen(QPen(c, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(15 * scale, 18 * scale), QPointF(9 * scale, 12 * scale), QPointF(15 * scale, 6 * scale)])
        elif name == "chevron_right":
            p.setPen(QPen(c, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline([QPointF(9 * scale, 18 * scale), QPointF(15 * scale, 12 * scale), QPointF(9 * scale, 6 * scale)])
        elif name in ("record", "rec"):
            p.setBrush(QBrush(c))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(6 * scale, 6 * scale, 12 * scale, 12 * scale))
        elif name == "pause":
            p.setBrush(QBrush(c))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(6 * scale, 5 * scale, 4 * scale, 14 * scale), 1 * scale, 1 * scale)
            p.drawRoundedRect(QRectF(14 * scale, 5 * scale, 4 * scale, 14 * scale), 1 * scale, 1 * scale)
        elif name == "stop":
            p.setBrush(QBrush(c))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(6 * scale, 6 * scale, 12 * scale, 12 * scale), 2 * scale, 2 * scale)
        elif name in ("camera", "camera-photo", "screenshot"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(3 * scale, 7 * scale, 18 * scale, 13 * scale), 2.5 * scale, 2.5 * scale)
            p.drawEllipse(QRectF(8.5 * scale, 10.5 * scale, 7 * scale, 7 * scale))
            p.drawLine(QPointF(8 * scale, 7 * scale), QPointF(9.5 * scale, 4.5 * scale))
            p.drawLine(QPointF(9.5 * scale, 4.5 * scale), QPointF(14.5 * scale, 4.5 * scale))
            p.drawLine(QPointF(14.5 * scale, 4.5 * scale), QPointF(16 * scale, 7 * scale))
        elif name in ("video", "screen_recording", "camera-video", "camera_video", "screencast", "screen-recorder", "screen_recorder", "vitre-screcorder", "vitre-scsaver", "scsaver", "recorder"):
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(3 * scale, 6 * scale, 12 * scale, 12 * scale), 2 * scale, 2 * scale)
            poly = [QPointF(15 * scale, 10 * scale), QPointF(21 * scale, 6.5 * scale),
                    QPointF(21 * scale, 17.5 * scale), QPointF(15 * scale, 14 * scale)]
            p.setBrush(QBrush(c))
            p.drawPolygon(poly)
            p.setBrush(QBrush(QColor("#ef4444")))
            p.drawEllipse(QRectF(7 * scale, 10 * scale, 4 * scale, 4 * scale))
        elif name in ("crop", "selection", "area"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(6 * scale, 2 * scale), QPointF(6 * scale, 18 * scale))
            p.drawLine(QPointF(6 * scale, 18 * scale), QPointF(22 * scale, 18 * scale))
            p.drawLine(QPointF(18 * scale, 22 * scale), QPointF(18 * scale, 6 * scale))
            p.drawLine(QPointF(18 * scale, 6 * scale), QPointF(2 * scale, 6 * scale))
        elif name in ("file", "file_plain", "document"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(4 * scale, 2 * scale, 16 * scale, 20 * scale), 2 * scale, 2 * scale)
            p.drawLine(QPointF(8 * scale, 8 * scale), QPointF(16 * scale, 8 * scale))
            p.drawLine(QPointF(8 * scale, 12 * scale), QPointF(16 * scale, 12 * scale))
            p.drawLine(QPointF(8 * scale, 16 * scale), QPointF(12 * scale, 16 * scale))
        elif name in ("folder_open", "folder"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(2 * scale, 7 * scale, 20 * scale, 14 * scale), 2 * scale, 2 * scale)
            p.drawPolyline([QPointF(2 * scale, 11 * scale), QPointF(8 * scale, 4 * scale), QPointF(14 * scale, 4 * scale), QPointF(16 * scale, 7 * scale)])
        elif name in ("zoom_in", "zoom"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(3 * scale, 3 * scale, 13 * scale, 13 * scale))
            p.drawLine(QPointF(13 * scale, 13 * scale), QPointF(20 * scale, 20 * scale))
            p.drawLine(QPointF(9.5 * scale, 6.5 * scale), QPointF(9.5 * scale, 12.5 * scale))
            p.drawLine(QPointF(6.5 * scale, 9.5 * scale), QPointF(12.5 * scale, 9.5 * scale))
        elif name == "zoom_out":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(3 * scale, 3 * scale, 13 * scale, 13 * scale))
            p.drawLine(QPointF(13 * scale, 13 * scale), QPointF(20 * scale, 20 * scale))
            p.drawLine(QPointF(6.5 * scale, 9.5 * scale), QPointF(12.5 * scale, 9.5 * scale))
        elif name in ("refresh_cw", "rotate_cw"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawArc(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale), 45 * 16, 270 * 16)
            p.drawLine(QPointF(16 * scale, 4 * scale), QPointF(20 * scale, 4 * scale))
            p.drawLine(QPointF(20 * scale, 4 * scale), QPointF(20 * scale, 8 * scale))
        elif name in ("maximize", "fullscreen"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            # 4 corners
            p.drawPolyline([QPointF(7 * scale, 3 * scale), QPointF(3 * scale, 3 * scale), QPointF(3 * scale, 7 * scale)])
            p.drawPolyline([QPointF(17 * scale, 3 * scale), QPointF(21 * scale, 3 * scale), QPointF(21 * scale, 7 * scale)])
            p.drawPolyline([QPointF(3 * scale, 17 * scale), QPointF(3 * scale, 21 * scale), QPointF(7 * scale, 21 * scale)])
            p.drawPolyline([QPointF(21 * scale, 17 * scale), QPointF(21 * scale, 21 * scale), QPointF(17 * scale, 21 * scale)])
        elif name in ("check_square", "select_all"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(3 * scale, 3 * scale, 18 * scale, 18 * scale), 2 * scale, 2 * scale)
            p.drawPolyline([QPointF(7 * scale, 12 * scale), QPointF(10 * scale, 15 * scale), QPointF(16 * scale, 9 * scale)])
        elif name in ("filmstrip", "film_strip", "thumbnail_strip"):
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1.8 * scale, 4.2 * scale, 20.4 * scale, 15.6 * scale), 2.4 * scale, 2.4 * scale)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(c))
            for row_y in (6.1, 16.2):
                for col_x in (4.4, 8.9, 13.4, 17.9):
                    p.drawRoundedRect(QRectF(col_x * scale, row_y * scale, 1.7 * scale, 1.7 * scale), 0.4 * scale, 0.4 * scale)
            p.setBrush(QBrush(QColor(c.red(), c.green(), c.blue(), 90)))
            for col_x in (4.4, 10.1, 15.8):
                p.drawRoundedRect(QRectF(col_x * scale, 9.0 * scale, 3.9 * scale, 6.0 * scale), 0.7 * scale, 0.7 * scale)
        else:
            # Universal modern squircle app tile with subtle gradient
            from PySide6.QtGui import QLinearGradient
            grad = QLinearGradient(0, 0, size, size)
            grad.setColorAt(0.0, QColor(56, 189, 248))
            grad.setColorAt(1.0, QColor(37, 99, 235))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            rect = QRectF(1 * scale, 1 * scale, 22 * scale, 22 * scale)
            r = 5.0 * scale
            p.drawRoundedRect(rect, r, r)

            clean_name = name.replace("-", "").replace("_", "") if name else ""
            char = (clean_name[:1].upper() if clean_name and clean_name.isalnum() else "F")
            font = QFont("Inter, Ubuntu, sans-serif", max(7, int(11 * scale)), QFont.Bold)
            p.setFont(font)
            p.setPen(QColor(255, 255, 255))
            p.drawText(rect, Qt.AlignCenter, char)

        p.end()
        return pixmap

    @classmethod
    def _create_fallback_pixmap(cls, size: int, color: str) -> QPixmap:
        return cls._draw_vector_fallback("app", size, color)

    @staticmethod
    def volume_icon_name(volume: int, muted: bool = False) -> str:
        """Maps a 0-100 volume level to a level-appropriate speaker icon."""
        try:
            level = max(0, min(100, int(volume)))
        except (TypeError, ValueError):
            level = 0
        if muted or level == 0:
            return "volume_mute"
        if level <= 33:
            return "volume_low"
        if level <= 66:
            return "volume_medium"
        return "volume_high"

    @staticmethod
    def wifi_icon_name(signal: int, connected: bool = True,
                       enabled: bool = True) -> str:
        """Maps Wi-Fi state and 0-100 signal strength to a status icon."""
        if not enabled or not connected:
            return "wifi_off"
        try:
            level = max(0, min(100, int(signal)))
        except (TypeError, ValueError):
            level = 0
        if level <= 33:
            return "wifi_low"
        if level <= 66:
            return "wifi_medium"
        return "wifi_high"

    @staticmethod
    def get_installed_system_icon_themes():
        return get_installed_system_icon_themes()

    @staticmethod
    def get_icon_for_file(path_or_name):
        return get_icon_for_file(path_or_name)

    @classmethod
    def get_pixmap(cls, name_or_source: Union[str, QPixmap, QIcon], size: int = 16, color: str = "#ffffff", fixed: bool = False) -> QPixmap:
        """Alias for pixmap() with (source, size, color) or (source, color, size) tolerance."""
        return cls.pixmap(name_or_source, color=color, size=size, fixed=fixed)

    @classmethod
    def get_icon(cls, name_or_source: Union[str, QPixmap, QIcon], size: int = 16, color: str = "#ffffff", fixed: bool = False) -> QIcon:
        """Alias for icon()."""
        return cls.icon(name_or_source, color=color, size=size, fixed=fixed)

    @classmethod
    def init_from_config(cls):
        """Initializes active theme from saved user configuration."""
        try:
            from src.vitre_shell.core.config import config
            theme_id = config.get("theme.iconTheme", "vitre-default")
            if theme_id:
                cls._current_theme = theme_id
                if theme_id.startswith("system:"):
                    QIcon.setThemeName(theme_id.replace("system:", ""))
        except Exception:
            pass


# Unified alias for global usage
IconHelper = SvgIconHelper

# Auto-initialize theme state on import
SvgIconHelper.init_from_config()

__all__ = ["SvgIconHelper", "IconHelper", "HAS_SVG", "get_installed_system_icon_themes", "get_icon_for_file"]
