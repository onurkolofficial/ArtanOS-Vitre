"""
Vitre Desktop Environment - Applications Manager
Scans and parses system .desktop files, resolves localized names/comments,
maps categories dynamically with i18n support, and executes applications.
"""

import os
import re
import sys
import subprocess
import configparser
from pathlib import Path
from typing import List, Dict, Any
import logging

from src.vitre_shell.i18n import _, get_current_language

logger = logging.getLogger("Artan Linux.Apps")

# Language-neutral sentinel for "show every category" (displayed translated).
ALL = "all"

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent

APP_DIRS = [
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "applications",
    Path("/var/lib/flatpak/exports/share/applications"),
    Path.home() / ".local/share/flatpak/exports/share/applications",
    Path("/var/lib/snapd/desktop/applications"),
    PROJECT_ROOT / "config" / "xdg",
]

CATEGORY_KEY_MAP = {
    "Development": "Development",
    "Office": "Office",
    "Graphics": "Graphics",
    "Multimedia": "Multimedia",
    "AudioVideo": "Multimedia",
    "Audio": "Multimedia",
    "Video": "Multimedia",
    "Network": "Network",
    "System": "System",
    "Utility": "Utility",
    "Settings": "Settings",
    "Game": "Games",
    "Games": "Games",
}


class AppsManager:
    ALL = "all"

    def __init__(self):
        self._apps: List[Dict[str, Any]] = []
        self._categories: List[str] = [ALL]
        self.rescan()

    @property
    def apps(self) -> List[Dict[str, Any]]:
        return self._apps

    @property
    def categories(self) -> List[str]:
        return self._categories

    def rescan(self) -> None:
        """Scan real installed system applications from .desktop files and system paths."""
        apps_dict = {}
        curr_lang = get_current_language()

        # 1. Scan standard Linux and project .desktop directories
        for app_dir in APP_DIRS:
            if not app_dir.exists():
                continue
            for file_path in app_dir.glob("*.desktop"):
                try:
                    app_info = self._parse_desktop_file(file_path, curr_lang)
                    if app_info and not app_info.get("nodisplay", False):
                        apps_dict[app_info["id"]] = app_info
                except Exception as e:
                    logger.debug(f"Error parsing {file_path}: {e}")

        # 2. If running on Windows host, scan Start Menu for real installed applications
        if sys.platform == "win32":
            self._scan_windows_start_menu(apps_dict)

        # 3. If no desktop files were discovered at all, provide real Artan Linux system entries
        if not apps_dict:
            self._apps = self._get_default_linos_apps()
        else:
            self._apps = sorted(list(apps_dict.values()), key=lambda x: x["name"].lower())

        cats = set()
        for app in self._apps:
            cats.add(app.get("category_display", _("Utility")))
        self._categories = [ALL] + sorted(list(cats))

    def _parse_desktop_file(self, path: Path, lang: str = "tr") -> Dict[str, Any]:
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.read(path, encoding="utf-8", errors="ignore")
        if not cp.has_section("Desktop Entry"):
            return None

        entry = cp["Desktop Entry"]
        if entry.get("Type", "Application") != "Application":
            return None

        # Multilingual Name: Name[tr], Name[de], Name[fr], fallback to Name
        name = entry.get(f"Name[{lang}]", entry.get("Name", path.stem))
        exec_cmd = entry.get("Exec", "")
        # Remove %u, %f, %U etc.
        exec_clean = re.sub(r"%[a-zA-Z]", "", exec_cmd).strip()
        icon = entry.get("Icon", "application-x-executable")
        comment = entry.get(f"Comment[{lang}]", entry.get("Comment", ""))
        nodisplay = entry.getboolean("NoDisplay", fallback=False)
        categories_raw = entry.get("Categories", "").split(";")

        cat_key = "Utility"
        for c in categories_raw:
            c = c.strip()
            if c in CATEGORY_KEY_MAP:
                cat_key = CATEGORY_KEY_MAP[c]
                break

        return {
            "id": path.stem,
            "name": name,
            "exec": exec_clean,
            "icon": icon,
            "comment": comment,
            "nodisplay": nodisplay,
            "category_key": cat_key,
            "category_display": _(cat_key),
            "path": str(path)
        }

    def _scan_windows_start_menu(self, apps_dict: dict):
        """Scan real installed programs from Windows Start Menu."""
        dirs_to_scan = []
        appdata = os.environ.get("APPDATA")
        if appdata:
            dirs_to_scan.append(Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
        progdata = os.environ.get("ProgramData")
        if progdata:
            dirs_to_scan.append(Path(progdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs")

        ignore_names = {"uninstall", "help", "readme", "documentation", "settings"}

        for p_dir in dirs_to_scan:
            if not p_dir.exists():
                continue
            for lnk in p_dir.rglob("*.lnk"):
                stem = lnk.stem
                if any(ign in stem.lower() for ign in ignore_names):
                    continue
                app_id = re.sub(r"[^a-zA-Z0-9_-]", "_", stem.lower())
                if app_id not in apps_dict:
                    # Categorize based on keywords
                    cat_key = "Utility"
                    s_lower = stem.lower()
                    if any(k in s_lower for k in ("code", "visual studio", "git", "python", "pycharm")):
                        cat_key = "Development"
                    elif any(k in s_lower for k in ("word", "excel", "powerpoint", "office", "writer", "calc")):
                        cat_key = "Office"
                    elif any(k in s_lower for k in ("photoshop", "gimp", "paint", "draw", "inkscape", "blender")):
                        cat_key = "Graphics"
                    elif any(k in s_lower for k in ("media", "player", "vlc", "spotify", "music", "video")):
                        cat_key = "Multimedia"
                    elif any(k in s_lower for k in ("chrome", "firefox", "edge", "browser", "opera", "discord", "telegram")):
                        cat_key = "Network"
                    elif any(k in s_lower for k in ("terminal", "command", "powershell", "system", "task")):
                        cat_key = "System"

                    apps_dict[app_id] = {
                        "id": app_id,
                        "name": stem,
                        "exec": f'cmd /c start "" "{lnk}"',
                        "icon": "application-x-executable",
                        "comment": stem,
                        "nodisplay": False,
                        "category_key": cat_key,
                        "category_display": _(cat_key),
                        "path": str(lnk)
                    }

    def _get_default_linos_apps(self) -> List[Dict[str, Any]]:
        """Real Artan Linux desktop environment native applications."""
        return [
            {
                "id": "vitre-settings",
                "name": _("Vitre Settings"),
                "exec": "vitre-settings",
                "icon": "preferences-system",
                "comment": _("System & desktop preferences control center"),
                "category_key": "Settings",
                "category_display": _("Settings")
            },
            {
                "id": "vitre-terminal",
                "name": _("Terminal"),
                "exec": "vitre-terminal",
                "icon": "utilities-terminal",
                "comment": _("Command line terminal emulator"),
                "category_key": "System",
                "category_display": _("System")
            },
            {
                "id": "vitre-files",
                "name": _("Files"),
                "exec": "vitre-files",
                "icon": "system-file-manager",
                "comment": _("File and folder manager"),
                "category_key": "System",
                "category_display": _("System")
            },
            {
                "id": "vitre-store",
                "name": _("Vitre Store"),
                "exec": "vitre-store",
                "icon": "system-software-install",
                "comment": _("Application package installer and store"),
                "category_key": "System",
                "category_display": _("System")
            }
        ]

    def search(self, query: str, category: str = ALL) -> List[Dict[str, Any]]:
        q = query.strip().lower()
        results = []
        for app in self._apps:
            if category != ALL and app.get("category_display") != category:
                continue
            if not q:
                results.append(app)
                continue
            name_score = app["name"].lower().find(q)
            comm_score = app["comment"].lower().find(q)
            if name_score != -1 or comm_score != -1:
                results.append(app)
        return results

    def launch(self, app_id_or_exec: str) -> bool:
        target_exec = app_id_or_exec
        for app in self._apps:
            if app["id"] == app_id_or_exec:
                target_exec = app["exec"]
                break

        if not target_exec:
            return False

        # Smart fallback for internal Artan Linux apps
        if target_exec == "vitre-settings" or app_id_or_exec == "vitre-settings":
            settings_script = PROJECT_ROOT / "src" / "vitre_settings" / "main.py"
            if settings_script.exists():
                try:
                    subprocess.Popen([sys.executable, str(settings_script)], start_new_session=True)
                    return True
                except Exception as e:
                    logger.debug(f"Direct script launch failed, trying target_exec: {e}")

        if target_exec == "vitre-terminal" or app_id_or_exec == "vitre-terminal":
            terminal_script = PROJECT_ROOT / "src" / "vitre_terminal" / "main.py"
            if terminal_script.exists():
                try:
                    subprocess.Popen([sys.executable, str(terminal_script)], start_new_session=True)
                    return True
                except Exception as e:
                    logger.debug(f"Direct script launch failed, trying target_exec: {e}")

        try:
            subprocess.Popen(target_exec, shell=True, start_new_session=True)
            return True
        except Exception as e:
            logger.error(f"Failed to launch '{target_exec}': {e}")
            return False


apps_manager = AppsManager()
