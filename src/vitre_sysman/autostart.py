# -*- coding: utf-8 -*-
"""
Vitre System Manager - Autostart (Başlangıç) Manager
Manages XDG autostart entries (~/.config/autostart + /etc/xdg/autostart).

Enable/disable model (XDG standard):
- An entry is enabled by default when its .desktop file exists and
  Hidden != true / X-GNOME-Autostart-enabled != false.
- Disabling creates/updates ~/.config/autostart/<id>.desktop with Hidden=true.
- Enabling removes the Hidden=true override (or copies the system file
  without the Hidden flag).
"""

import os
from pathlib import Path
from typing import Dict, List, Any, Optional


USER_DIR_ENV = "VITRE_TEST_AUTOSTART_DIR"


def user_autostart_dir() -> Path:
    override = os.environ.get(USER_DIR_ENV)
    if override:
        return Path(override)
    return Path.home() / ".config" / "autostart"


def system_autostart_dirs() -> List[Path]:
    dirs: List[Path] = []
    for cand in ("/etc/xdg/autostart", "/usr/share/gdm/autostart", "/usr/share/gnome/autostart"):
        try:
            p = Path(cand)
            if p.is_dir():
                dirs.append(p)
        except Exception:
            continue
    # Extra dirs for tests / custom deployments
    extra = os.environ.get("VITRE_TEST_AUTOSTART_SYSTEM_DIRS", "")
    for part in extra.split(os.pathsep):
        part = part.strip()
        if part:
            try:
                p = Path(part)
                if p.is_dir():
                    dirs.append(p)
            except Exception:
                continue

    # Workspace fallback for development / local runs
    try:
        repo_autostart = Path(__file__).resolve().parent.parent.parent / "config" / "xdg" / "autostart"
        if repo_autostart.is_dir() and repo_autostart not in dirs:
            dirs.append(repo_autostart)
    except Exception:
        pass

    return dirs


def _parse_desktop(path: Path) -> Dict[str, str]:
    """Minimal .desktop parser returning first [Desktop Entry] keys."""
    data: Dict[str, str] = {}
    try:
        in_entry = False
        seen_entry = False
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("["):
                    in_entry = line.strip().lower() == "[desktop entry]"
                    if in_entry:
                        seen_entry = True
                    continue
                if not in_entry:
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    # Keep first occurrence; localized keys (Name[tr]) override base
                    if k.endswith("]") and "[" in k:
                        base = k.split("[")[0]
                        data[base] = v.strip()
                    else:
                        data.setdefault(k, v.strip())
        if not seen_entry:
            return {}
    except Exception:
        return {}
    return data


def _is_hidden(data: Dict[str, str]) -> bool:
    if data.get("Hidden", "false").strip().lower() == "true":
        return True
    gnome_flag = data.get("X-GNOME-Autostart-enabled", "").strip().lower()
    if gnome_flag == "false":
        return True
    return False


def list_entries() -> List[Dict[str, Any]]:
    """Lists merged autostart entries (system + user overrides)."""
    merged: Dict[str, Dict[str, Any]] = {}

    def _add_from(path: Path, source: str):
        data = _parse_desktop(path)
        if not data:
            return
        if data.get("Type", "Application").lower() != "application":
            return
        entry_id = path.name
        name = data.get("Name", path.stem)
        merged[entry_id] = {
            "id": entry_id,
            "name": name,
            "description": data.get("Comment", ""),
            "exec": data.get("Exec", ""),
            "icon": data.get("Icon", "app"),
            "enabled": not _is_hidden(data),
            "source": source,
            "path": str(path),
        }

    for d in system_autostart_dirs():
        try:
            for child in sorted(d.iterdir()):
                if child.suffix == ".desktop" and child.is_file():
                    _add_from(child, "system")
        except Exception:
            continue

    user_dir = user_autostart_dir()
    try:
        if user_dir.is_dir():
            for child in sorted(user_dir.iterdir()):
                if child.suffix == ".desktop" and child.is_file():
                    _add_from(child, "user")
    except Exception:
        pass

    entries = sorted(merged.values(), key=lambda e: e["name"].lower())
    return entries


def _write_user_override(entry_id: str, base_data: Optional[Dict[str, str]], enabled: bool) -> bool:
    """Writes ~/.config/autostart/<id> with or without Hidden=true."""
    try:
        user_dir = user_autostart_dir()
        user_dir.mkdir(parents=True, exist_ok=True)
        target = user_dir / entry_id
        lines: List[str] = []
        data = dict(base_data or {})
        if enabled:
            data.pop("Hidden", None)
            # Drop GNOME disable flag as well
            if data.get("X-GNOME-Autostart-enabled", "").lower() == "false":
                data.pop("X-GNOME-Autostart-enabled", None)
        else:
            data["Hidden"] = "true"

        if not data.get("Type"):
            data["Type"] = "Application"
        if not data.get("Name"):
            data["Name"] = Path(entry_id).stem
        if not data.get("Exec"):
            # Keep a harmless Exec so the file stays valid
            data["Exec"] = "true"

        lines.append("[Desktop Entry]")
        for key in ("Type", "Name", "Comment", "Exec", "Icon", "Hidden",
                    "X-GNOME-Autostart-enabled", "Terminal", "Categories"):
            if key in data:
                lines.append(f"{key}={data[key]}")
        # Preserve any other keys
        for key, val in data.items():
            if key not in ("Type", "Name", "Comment", "Exec", "Icon", "Hidden",
                            "X-GNOME-Autostart-enabled", "Terminal", "Categories"):
                lines.append(f"{key}={val}")
        lines.append("")
        target.write_text("\n".join(lines), encoding="utf-8")
        return True
    except Exception:
        return False


def set_enabled(entry_id: str, enabled: bool) -> bool:
    """Enables or disables an autostart entry by id (filename)."""
    if not entry_id or "/" in entry_id or "\\" in entry_id:
        return False
    if not entry_id.endswith(".desktop"):
        entry_id = entry_id + ".desktop"

    user_dir = user_autostart_dir()
    user_file = user_dir / entry_id

    if enabled:
        # If user override disables it, rewrite without Hidden flag.
        # If no user file but system file exists, copy system content enabled.
        if user_file.is_file():
            data = _parse_desktop(user_file)
            if not _is_hidden(data):
                return True  # already enabled
            return _write_user_override(entry_id, data, True)
        # Look for system source to copy metadata
        base: Optional[Dict[str, str]] = None
        for d in system_autostart_dirs():
            cand = d / entry_id
            if cand.is_file():
                base = _parse_desktop(cand)
                break
        if base is None:
            return False  # unknown entry
        if not _is_hidden(base):
            return True  # system default already enabled, nothing to do
        return _write_user_override(entry_id, base, True)

    # Disable: write Hidden=true override (copy metadata when possible)
    base: Optional[Dict[str, str]] = None
    if user_file.is_file():
        base = _parse_desktop(user_file)
        if _is_hidden(base):
            return True  # already disabled
    else:
        for d in system_autostart_dirs():
            cand = d / entry_id
            if cand.is_file():
                base = _parse_desktop(cand)
                break
    if base is None and not user_file.is_file():
        return False  # unknown entry
    return _write_user_override(entry_id, base or {}, False)


def is_enabled(entry_id: str) -> bool:
    """Checks whether an autostart entry is enabled."""
    if not entry_id:
        return False
    if not entry_id.endswith(".desktop"):
        entry_id = entry_id + ".desktop"
    for item in list_entries():
        if item.get("id") == entry_id:
            return bool(item.get("enabled", True))
    return True
