"""
Vitre Desktop Environment - Applications Manager
Scans and parses system .desktop files, resolves localized names/comments,
maps categories dynamically with i18n support, and executes applications.
"""

import os
import re
import sys
import shutil
import shlex
import subprocess
import configparser
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple
import logging

from src.vitre_shell.core.i18n import _, get_current_language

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
    "Utility": "Utilities",
    "Utilities": "Utilities",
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
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("language_changed", lambda _: self.rescan())
        except Exception:
            pass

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
            self._apps = self._get_default_artan_apps()
        else:
            # Enforce deduplication: ensure only one Settings and System Manager entry exists
            settings_found = False
            sysman_found = False
            diskman_found = False
            deduped = {}
            for app_id, app in apps_dict.items():
                if app_id == "vitre-settings" or app.get("exec") == "vitre-settings" or app.get("name") == _("Settings"):
                    if settings_found:
                        continue
                    settings_found = True
                    deduped["vitre-settings"] = app
                elif app_id in ("vitre-sysman",) or app.get("exec") in ("vitre-sysman",) or app.get("name") == _("System Manager"):
                    if sysman_found:
                        continue
                    sysman_found = True
                    app["id"] = "vitre-sysman"
                    deduped["vitre-sysman"] = app
                elif app_id in ("vitre-diskman",) or app.get("exec") in ("vitre-diskman",) or app.get("name") in (_("Disk Manager"), "Disk Manager", "Disk Yöneticisi"):
                    if diskman_found:
                        continue
                    diskman_found = True
                    app["id"] = "vitre-diskman"
                    deduped["vitre-diskman"] = app
                else:
                    deduped[app_id] = app
            self._all_apps = sorted(list(deduped.values()), key=lambda x: x["name"].lower())
            self._apps = list(self._all_apps)

        from src.vitre_shell.core.config import config
        disabled_apps = set(config.get("launcher.disabled_apps", default=[]))
        for a in self._all_apps:
            a_id = a.get("id", "").lower().replace(".desktop", "").strip()
            a_exec = a.get("exec", "").lower().split()[0] if a.get("exec") else ""
            a["is_disabled"] = (a_id in disabled_apps or a_exec in disabled_apps)

        if disabled_apps:
            self._apps = [a for a in self._all_apps if not a.get("is_disabled")]
        else:
            self._apps = list(self._all_apps)

        cats = set()
        for app in self._apps:
            cats.add(app.get("category_display", _("Utility")))
        self._categories = [ALL] + sorted(list(cats))

    def get_all_apps(self, include_disabled: bool = True) -> List[Dict[str, Any]]:
        """Returns all discovered applications, optionally including disabled ones."""
        if not hasattr(self, "_all_apps") or not self._all_apps:
            return list(self._apps)
        if include_disabled:
            return list(self._all_apps)
        return [a for a in self._all_apps if not a.get("is_disabled")]

    def disable_app(self, app_id: str) -> None:
        from src.vitre_shell.core.config import config
        clean_id = app_id.lower().replace(".desktop", "").strip()
        disabled = list(config.get("launcher.disabled_apps", default=[]))
        if clean_id not in disabled:
            disabled.append(clean_id)
            config.set("launcher.disabled_apps", disabled)
        self.rescan()

    def enable_app(self, app_id: str) -> None:
        from src.vitre_shell.core.config import config
        clean_id = app_id.lower().replace(".desktop", "").strip()
        disabled = list(config.get("launcher.disabled_apps", default=[]))
        if clean_id in disabled:
            disabled.remove(clean_id)
            config.set("launcher.disabled_apps", disabled)
        self.rescan()

    def is_app_disabled(self, app_id: str) -> bool:
        from src.vitre_shell.core.config import config
        clean_id = app_id.lower().replace(".desktop", "").strip()
        disabled = config.get("launcher.disabled_apps", default=[])
        return clean_id in disabled

    def get_app_binary_name(self, app: dict) -> str:
        """Extracts the primary executable binary name for an application."""
        exec_cmd = app.get("exec", "")
        if not exec_cmd:
            return app.get("id", "").replace(".desktop", "").strip()
        try:
            tokens = shlex.split(exec_cmd)
            for t in tokens:
                if t.startswith("%") or "=" in t:
                    continue
                bn = Path(t).name.lower()
                if bn:
                    return bn
        except Exception:
            pass
        return Path(exec_cmd.split()[0]).name.lower() if exec_cmd else ""

    def get_running_process_map(self) -> Dict[str, List[int]]:
        """
        Scans system processes once and returns a mapping of
        {normalized_process_name: [pids]}.
        Used for fast batch checking of running status across all apps.
        """
        proc_map: Dict[str, List[int]] = {}
        my_pid = os.getpid()
        my_ppid = os.getppid() if hasattr(os, "getppid") else 0

        if sys.platform != "win32":
            proc_dir = Path("/proc")
            if proc_dir.exists():
                for p in proc_dir.iterdir():
                    if not p.is_dir() or not p.name.isdigit():
                        continue
                    try:
                        pid = int(p.name)
                        if pid == my_pid or pid == my_ppid:
                            continue
                        cmdline_file = p / "cmdline"
                        if cmdline_file.exists():
                            raw = cmdline_file.read_bytes().replace(b"\x00", b" ").decode("utf-8", errors="ignore").lower()
                            for token in raw.split():
                                t_base = Path(token).name.lower()
                                proc_map.setdefault(t_base, []).append(pid)
                                proc_map.setdefault(token.lower(), []).append(pid)
                    except Exception:
                        continue
        else:
            try:
                output = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"], text=True, stderr=subprocess.DEVNULL)
                for line in output.splitlines():
                    parts = [p.strip('"') for p in line.split('","')]
                    if len(parts) >= 2:
                        img_name = parts[0].lower()
                        if parts[1].isdigit():
                            pid = int(parts[1])
                            if pid != my_pid:
                                proc_map.setdefault(img_name, []).append(pid)
                                base = img_name.replace(".exe", "")
                                proc_map.setdefault(base, []).append(pid)
            except Exception:
                pass

        return proc_map

    def get_app_pids(self, app: dict, proc_map: Optional[Dict[str, List[int]]] = None) -> List[int]:
        """Finds active process IDs corresponding to this application."""
        bin_name = self.get_app_binary_name(app)
        if not bin_name:
            return []
        pids = []
        clean_id = app.get("id", "").lower().replace(".desktop", "").strip()

        if proc_map is not None:
            bin_lower = bin_name.lower()
            exe_lower = bin_lower if bin_lower.endswith(".exe") else f"{bin_lower}.exe"
            if bin_lower in proc_map:
                pids.extend(proc_map[bin_lower])
            if exe_lower in proc_map:
                pids.extend(proc_map[exe_lower])
            if clean_id and clean_id in proc_map:
                pids.extend(proc_map[clean_id])
            return sorted(list(set(pids)))

        # On-demand single scan
        pm = self.get_running_process_map()
        return self.get_app_pids(app, proc_map=pm)

    def is_app_running(self, app: dict, proc_map: Optional[Dict[str, List[int]]] = None) -> bool:
        """Returns True if the application has active running processes."""
        return len(self.get_app_pids(app, proc_map=proc_map)) > 0

    def force_stop_app(self, app: dict) -> bool:
        """Forcefully terminates all active processes associated with the app."""
        pids = self.get_app_pids(app)
        if not pids:
            return False
        success = False
        for pid in pids:
            try:
                if sys.platform != "win32":
                    import signal
                    os.kill(pid, signal.SIGKILL)
                    success = True
                else:
                    subprocess.run(["taskkill", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    success = True
            except Exception as e:
                logger.debug(f"Failed to kill PID {pid}: {e}")
        return success

    def get_app_storage_info(self, app: dict) -> Dict[str, Any]:
        """Calculates cache, user data, and total storage sizes for the application."""
        bin_name = self.get_app_binary_name(app)
        clean_id = app.get("id", "").lower().replace(".desktop", "").strip()
        names = set(filter(None, [bin_name, clean_id, app.get("name", "").lower()]))

        home = Path.home()
        cache_dirs = []
        data_dirs = []

        for n in names:
            # Cache: ~/.cache/<n>
            c = home / ".cache" / n
            if c.exists() and c not in cache_dirs:
                cache_dirs.append(c)
            # Config: ~/.config/<n>
            cfg = home / ".config" / n
            if cfg.exists() and cfg not in data_dirs:
                data_dirs.append(cfg)
            # Local Share: ~/.local/share/<n>
            loc = home / ".local" / "share" / n
            if loc.exists() and loc not in data_dirs:
                data_dirs.append(loc)

        def _calc_size(paths: List[Path]) -> int:
            total = 0
            for p in paths:
                try:
                    if p.is_file():
                        total += p.stat().st_size
                    elif p.is_dir():
                        for root, _, files in os.walk(p):
                            for f in files:
                                try:
                                    fp = Path(root) / f
                                    if not fp.is_symlink():
                                        total += fp.stat().st_size
                                except Exception:
                                    pass
                except Exception:
                    pass
            return total

        cache_bytes = _calc_size(cache_dirs)
        data_bytes = _calc_size(data_dirs)

        # App binary / desktop size
        app_file_bytes = 0
        path_str = app.get("path", "")
        if path_str and Path(path_str).exists():
            try:
                app_file_bytes = Path(path_str).stat().st_size
            except Exception:
                pass

        total_bytes = cache_bytes + data_bytes + app_file_bytes

        return {
            "cache_bytes": cache_bytes,
            "data_bytes": data_bytes,
            "app_bytes": app_file_bytes,
            "total_bytes": total_bytes,
            "cache_dirs": cache_dirs,
            "data_dirs": data_dirs,
        }

    def clear_app_data(self, app: dict, clear_config: bool = False) -> bool:
        """Clears cache and optionally user data for the application."""
        info = self.get_app_storage_info(app)
        cleared = False
        for p in info["cache_dirs"]:
            try:
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                elif p.is_file():
                    p.unlink(missing_ok=True)
                cleared = True
            except Exception as e:
                logger.debug(f"Failed to clear cache {p}: {e}")

        if clear_config:
            for p in info["data_dirs"]:
                try:
                    if p.is_dir():
                        shutil.rmtree(p, ignore_errors=True)
                    elif p.is_file():
                        p.unlink(missing_ok=True)
                    cleared = True
                except Exception as e:
                    logger.debug(f"Failed to clear data {p}: {e}")

        return cleared


    def _parse_desktop_file(self, path: Path, lang: str = "tr") -> Dict[str, Any]:
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(path, encoding="utf-8")
        except Exception:
            try:
                cp.read(path)
            except Exception:
                return None
        if not cp.has_section("Desktop Entry"):
            return None

        entry = cp["Desktop Entry"]
        if entry.get("Type", "Application") != "Application":
            return None

        stem_lower = path.stem.lower()
        nodisplay = entry.getboolean("NoDisplay", fallback=False)
        categories_raw = [c.strip() for c in entry.get("Categories", "").split(";") if c.strip()]
        raw_name = entry.get("Name", "")

        # 1. Filter out session components, window managers, compositors, and hidden entries
        if (
            nodisplay
            or stem_lower in ("vitre-session", "session", "openbox", "picom", "compton", "obconf")
            or any(k in stem_lower for k in ("openbox", "obconf", "picom", "compton"))
            or any(k in raw_name.lower() for k in ("openbox", "picom", "compton"))
            or stem_lower in ("org.gnome.settings", "gnome-control-center")
            or "WindowManager" in categories_raw
        ):
            return None

        # 2. Validate TryExec if present: must exist and be executable
        try_exec = entry.get("TryExec", "").strip()
        if try_exec:
            if not shutil.which(try_exec) and not (Path(try_exec).is_file() and os.access(try_exec, os.X_OK)):
                return None

        # 3. Validate Exec command and binary
        exec_cmd = entry.get("Exec", "").strip()
        if not exec_cmd:
            return None

        # Remove %u, %f, %U, %F etc.
        exec_clean = re.sub(r"%[a-zA-Z]", "", exec_cmd).strip()
        if not exec_clean:
            return None

        # Extract primary binary to verify installation
        try:
            tokens = shlex.split(exec_clean)
            exec_binary = tokens[0] if tokens else ""
        except Exception:
            exec_binary = exec_clean.split()[0] if exec_clean.split() else ""

        # For non-internal applications, verify that executable binary exists on the system
        if not exec_binary.startswith("vitre-"):
            if not shutil.which(exec_binary) and not (Path(exec_binary).is_file() and os.access(exec_binary, os.X_OK)):
                return None

        lang_code = (lang or "en").split("_")[0].split("-")[0].lower()
        # Multilingual Name: Name[tr], Name[de], Name[fr], fallback to Name
        name_localized = entry.get(f"Name[{lang}]") or entry.get(f"Name[{lang_code}]")
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-sysman": _("System Manager"),
            "vitre-screcorder": _("Screen Recorder"),
            "vitre-scsaver": _("Screen Recorder"),
            "vitre-drivers": _("Driver Manager"),
            "vitre-photos": _("Photos"),
            "vitre-notepad": _("Notepad"),
            "vitre-clock": _("Clock"),
            "vitre-camera": _("Camera"),
            "vitre-mail": _("Mail"),
            "vitre-quickstart": _("Quick Start"),
            "vitre-videos": _("Videos"),
            "vitre-calculator": _("Calculator"),
            "vitre-archive": _("Archive Manager"),
            "vitre-diskman": _("Disk Manager"),
            "vitre-debinstaller": _("Package Installer"),
        }
        app_id = path.stem
        exec_binary_lower = exec_binary.lower() if exec_binary else ""
        sys_key = None
        if stem_lower in system_app_names:
            sys_key = stem_lower
        elif exec_binary_lower in system_app_names:
            sys_key = exec_binary_lower

        if sys_key:
            name = name_localized or system_app_names[sys_key]
        else:
            name = name_localized or entry.get("Name", path.stem)

        # CLI / Terminal apps (e.g. Vim, Nano, Htop) must be run inside a terminal emulator
        terminal = entry.getboolean("Terminal", fallback=False)
        if terminal and exec_clean:
            if not exec_clean.startswith("vitre-terminal") and not exec_clean.startswith("x-terminal-emulator"):
                exec_clean = f"vitre-terminal -e {exec_clean}"

        icon = entry.get("Icon", "application-x-executable")
        comment_localized = entry.get(f"Comment[{lang}]") or entry.get(f"Comment[{lang_code}]")
        system_app_comments = {
            "vitre-files": _("Manage, search, and organize files and folders"),
            "vitre-terminal": _("Modern and tabbed Artan Linux terminal emulator"),
            "vitre-settings": _("System, desktop, network, and hardware control center"),
            "vitre-store": _("Application package installer and store"),
            "vitre-sysman": _("System Manager"),
            "vitre-screcorder": _("Capture screen videos and high-quality screenshots"),
            "vitre-scsaver": _("Capture screen videos and high-quality screenshots"),
            "vitre-drivers": _("View, install and update hardware drivers"),
            "vitre-photos": _("View and edit photos and images"),
            "vitre-notepad": _("Fast and lightweight text editor and Markdown viewer"),
            "vitre-clock": _("World clock, alarms, stopwatch, and timer"),
            "vitre-camera": _("Take photos and record videos with your cameras"),
            "vitre-mail": _("Send, receive, and organize emails (Outlook, Gmail, Hotmail, Work, School)"),
            "vitre-quickstart": _("Artan system guide, help, tips, keyboard shortcuts and diagnostics"),
            "vitre-videos": _("Watch and manage videos and movies"),
            "vitre-calculator": _("Perform standard and scientific calculations with frosted acrylic glass interface"),
            "vitre-archive": _("Open, create and extract ZIP, RAR, TAR, 7Z and ISO archives"),
            "vitre-diskman": _("Manage disks, partitions, file systems and create bootable USB drives"),
        }
        if sys_key:
            comment = comment_localized or system_app_comments.get(sys_key, "")
        else:
            comment = comment_localized or entry.get("Comment", "")

        cat_key = "Utilities"
        for c in categories_raw:
            if c in CATEGORY_KEY_MAP:
                cat_key = CATEGORY_KEY_MAP[c]
                break

        keywords = entry.get(f"Keywords[{lang}]", entry.get("Keywords", ""))

        return {
            "id": app_id,
            "name": name,
            "exec": exec_clean,
            "icon": icon,
            "comment": comment,
            "keywords": keywords,
            "nodisplay": False,
            "terminal": terminal,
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

        ignore_names = {
            "uninstall", "help", "readme", "documentation", "settings",
            "openbox", "obconf", "picom", "compton", "session",
            "vitre-session", "vitre-settings"
        }

        for p_dir in dirs_to_scan:
            if not p_dir.exists():
                continue
            for lnk in p_dir.rglob("*.lnk"):
                lnk_str_lower = str(lnk).lower()
                # Exclude mirrored WSL / Linux distribution shortcuts to prevent broken stubs & duplicate entries
                if any(dist in lnk_str_lower for dist in ("\\debian\\", "\\ubuntu\\", "\\wsl\\", "/debian/", "/ubuntu/", "/wsl/")):
                    continue

                stem = lnk.stem
                stem_lower = stem.lower()
                if any(ign in stem_lower for ign in ignore_names):
                    continue

                # Also ignore window managers or compositors
                if any(k in stem_lower for k in ("openbox", "obconf", "picom", "compton")):
                    continue

                app_id = re.sub(r"[^a-zA-Z0-9_-]", "_", stem.lower())
                if app_id not in apps_dict:
                    # Categorize based on keywords
                    cat_key = "Utilities"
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

    def _get_default_artan_apps(self) -> List[Dict[str, Any]]:
        """Real Artan Linux desktop environment native applications."""
        return [
            {
                "id": "vitre-settings",
                "name": _("Settings"),
                "exec": "vitre-settings",
                "icon": "preferences-system",
                "comment": _("System, desktop, network, and hardware control center"),
                "category_key": "Settings",
                "category_display": _("Settings")
            },
            {
                "id": "vitre-terminal",
                "name": _("Vitre Terminal"),
                "exec": "vitre-terminal",
                "icon": "utilities-terminal",
                "comment": _("Modern and tabbed Artan Linux terminal emulator"),
                "category_key": "System",
                "category_display": _("System")
            },
            {
                "id": "vitre-files",
                "name": _("Vitre Files"),
                "exec": "vitre-files",
                "icon": "system-file-manager",
                "comment": _("Manage, search, and organize files and folders"),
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
            },
            {
                "id": "vitre-photos",
                "name": _("Photos"),
                "exec": "vitre-photos",
                "icon": "image",
                "comment": _("View and edit photos and images"),
                "category_key": "Graphics",
                "category_display": _("Graphics")
            },
            {
                "id": "vitre-notepad",
                "name": _("Notepad"),
                "exec": "vitre-notepad",
                "icon": "notepad",
                "comment": _("Fast and lightweight text editor and Markdown viewer"),
                "category_key": "Utilities",
                "category_display": _("Utilities")
            },
            {
                "id": "vitre-clock",
                "name": _("Clock"),
                "exec": "vitre-clock",
                "icon": "clock",
                "comment": _("World clock, alarms, stopwatch, and timer"),
                "category_key": "Utilities",
                "category_display": _("Utilities")
            },
            {
                "id": "vitre-mail",
                "name": _("Mail"),
                "exec": "vitre-mail",
                "icon": "mail",
                "comment": _("Send, receive, and organize emails (Outlook, Gmail, Hotmail, Work, School)"),
                "category_key": "Network",
                "category_display": _("Internet & Network")
            },
            {
                "id": "vitre-videos",
                "name": _("Videos"),
                "exec": "vitre-videos",
                "icon": "video",
                "comment": _("Watch and manage videos and movies"),
                "category_key": "AudioVideo",
                "category_display": _("Sound & Video")
            },
            {
                "id": "vitre-camera",
                "name": _("Camera"),
                "exec": "vitre-camera",
                "icon": "camera",
                "comment": _("Take photos and record videos with your cameras"),
                "category_key": "AudioVideo",
                "category_display": _("Sound & Video")
            },
            {
                "id": "vitre-sysman",
                "name": _("System Manager"),
                "exec": "vitre-sysman",
                "icon": "cpu",
                "comment": _("System Manager"),
                "category_key": "System",
                "category_display": _("System")
            },
            {
                "id": "vitre-diskman",
                "name": _("Disk Manager"),
                "exec": "vitre-diskman",
                "icon": "harddrive",
                "comment": _("Manage disks, partitions, file systems and create bootable USB drives"),
                "category_key": "System",
                "category_display": _("System")
            },
            {
                "id": "vitre-calculator",
                "name": _("Calculator"),
                "exec": "vitre-calculator",
                "icon": "calculator",
                "comment": _("Perform standard and scientific calculations with frosted acrylic glass interface"),
                "category_key": "Utilities",
                "category_display": _("Utilities")
            },
            {
                "id": "vitre-archive",
                "name": _("Archive Manager"),
                "exec": "vitre-archive",
                "icon": "package",
                "comment": _("Open, create and extract ZIP, RAR, TAR, 7Z and ISO archives"),
                "category_key": "Utilities",
                "category_display": _("Utilities")
            },
            {
                "id": "vitre-drivers",
                "name": _("Driver Manager"),
                "exec": "vitre-drivers",
                "icon": "driver",
                "comment": _("View, install and update hardware drivers"),
                "category_key": "Settings",
                "category_display": _("Settings")
            },
            {
                "id": "vitre-screcorder",
                "name": _("Screen Recorder"),
                "exec": "vitre-screcorder",
                "icon": "camera-video",
                "comment": _("Capture screen videos and high-quality screenshots"),
                "category_key": "Utilities",
                "category_display": _("Utilities")
            },
            {
                "id": "vitre-quickstart",
                "name": _("Quick Start"),
                "exec": "vitre-quickstart",
                "icon": "quickstart",
                "comment": _("Artan system guide, help, tips, keyboard shortcuts and diagnostics"),
                "category_key": "Help",
                "category_display": _("Help & Support")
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
            name_score = app.get("name", "").lower().find(q)
            comm_score = app.get("comment", "").lower().find(q)
            id_score = app.get("id", "").lower().find(q)
            exec_score = app.get("exec", "").lower().find(q)
            kw_score = app.get("keywords", "").lower().find(q)
            if name_score != -1 or comm_score != -1 or id_score != -1 or exec_score != -1 or kw_score != -1:
                results.append(app)
        return results

    def launch(self, app_id_or_exec: str, as_admin: bool = False) -> bool:
        target_exec = app_id_or_exec
        for app in self._apps:
            if app["id"] == app_id_or_exec:
                target_exec = app["exec"]
                break

        if not target_exec:
            return False

        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            cursor_service.start_app_launch_animation(duration_ms=6000, app_name=str(app_id_or_exec))
        except Exception:
            pass

        # Normalize for prefix checks (handle "vitre-terminal --working-directory ...")
        if isinstance(target_exec, str):
            target_exec = re.sub(r"%[a-zA-Z]", "", target_exec).strip()
        target_stripped = target_exec.strip() if isinstance(target_exec, str) else ""
        app_stripped = app_id_or_exec.strip() if isinstance(app_id_or_exec, str) else ""

        def _launch_python_script(script_rel: str, extra_args: list, elevated: bool = False) -> bool:
            script_path = PROJECT_ROOT / script_rel
            if script_path.exists():
                try:
                    args = list(extra_args)
                    env = os.environ.copy()
                    if elevated:
                        if "--as-admin" not in args and "--admin" not in args:
                            args.append("--as-admin")
                        env["VITRE_ADMIN"] = "1"
                        env["ARTAN_ADMIN"] = "1"
                    base_cmd = [sys.executable, str(script_path)] + args
                    subprocess.Popen(
                        base_cmd,
                        env=env,
                        start_new_session=True,
                    )
                    return True
                except Exception as e:
                    logger.debug(f"Direct script launch failed, trying target_exec: {e}")
            return False

        # Smart fallback for internal Artan Linux apps (support args like --working-directory)
        if target_stripped.startswith("vitre-settings") or app_stripped.startswith("vitre-settings"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=False) if isinstance(target_exec, str) else []
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-settings") else []
            except Exception:
                extra = []
            if _launch_python_script("src/vitre_settings/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                # Fallback to generic elevated launch
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-terminal") or app_stripped.startswith("vitre-terminal"):
            import shlex

            try:
                # shlex with posix=False keeps Windows paths intact; fallback to posix True
                try:
                    parts = shlex.split(target_exec, posix=True)
                except Exception:
                    parts = shlex.split(target_exec, posix=False)
                extra = parts[1:] if len(parts) > 1 and parts[0] == "vitre-terminal" else []
                # If no extra parsed (e.g. Windows quoted path with backslashes), try simple split
                if not extra and " " in target_exec:
                    # fallback: take everything after first space
                    extra = [target_exec.strip().split(" ", 1)[1]] if " " in target_exec.strip() else []
                    # shlex again for the remainder
                    try:
                        extra = shlex.split(extra[0], posix=True) if extra else []
                    except Exception:
                        pass
            except Exception:
                extra = []
            if _launch_python_script("src/vitre_terminal/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-mail") or app_stripped.startswith("vitre-mail"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-mail") else []
            except Exception:
                if " " in target_exec:
                    raw_arg = target_exec.strip().split(" ", 1)[1].strip().strip("'").strip('"')
                    extra = [raw_arg] if raw_arg else []
                else:
                    extra = []
            if _launch_python_script("src/vitre_mail/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-quickstart") or app_stripped.startswith("vitre-quickstart"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-quickstart") else []
            except Exception:
                if " " in target_exec:
                    raw_arg = target_exec.strip().split(" ", 1)[1].strip().strip("'").strip('"')
                    extra = [raw_arg] if raw_arg else []
                else:
                    extra = []
            if _launch_python_script("src/vitre_quickstart/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-notepad") or app_stripped.startswith("vitre-notepad"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-notepad") else []
            except Exception:
                if " " in target_exec:
                    raw_arg = target_exec.strip().split(" ", 1)[1].strip().strip("'").strip('"')
                    extra = [raw_arg] if raw_arg else []
                else:
                    extra = []
            extra = [p.strip("'\"") for p in extra if not p.startswith("%")]
            if _launch_python_script("src/vitre_notepad/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-photos") or app_stripped.startswith("vitre-photos"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-photos") else []
            except Exception:
                if " " in target_exec:
                    raw_arg = target_exec.strip().split(" ", 1)[1].strip().strip("'").strip('"')
                    extra = [raw_arg] if raw_arg else []
                else:
                    extra = []
            extra = [p.strip("'\"") for p in extra if not p.startswith("%")]
            if _launch_python_script("src/vitre_photos/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        if target_stripped.startswith("vitre-videos") or app_stripped.startswith("vitre-videos"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                extra = parts[1:] if len(parts) > 1 and parts[0].startswith("vitre-videos") else []
            except Exception:
                if " " in target_exec:
                    raw_arg = target_exec.strip().split(" ", 1)[1].strip().strip("'").strip('"')
                    extra = [raw_arg] if raw_arg else []
                else:
                    extra = []
            extra = [p.strip("'\"") for p in extra if not p.startswith("%")]
            if _launch_python_script("src/vitre_videos/main.py", extra, elevated=as_admin):
                return True
            if as_admin:
                return self._launch_elevated(target_exec)

        # Generic Vitre apps (vitre-files, vitre-store, vitre-sysman, etc.)
        if target_stripped.startswith("vitre-") or app_stripped.startswith("vitre-"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=(sys.platform != "win32"))
                app_name = parts[0] if parts else ""
                extra = [p.strip("'\"") for p in parts[1:] if not p.startswith("%")] if len(parts) > 1 else []
                if app_name == "vitre-sysman" or app_name.startswith("vitre-sysman"):
                    script_rel = "src/vitre_sysman/main.py"
                    if _launch_python_script(script_rel, extra, elevated=as_admin):
                        return True
                elif app_name.startswith("vitre-"):
                    mod = app_name.replace("-", "_")
                    script_rel = f"src/{mod}/main.py"
                    if _launch_python_script(script_rel, extra, elevated=as_admin):
                        return True
            except Exception:
                pass
            if as_admin:
                return self._launch_elevated(target_exec)

        # Prepare environment and flags for Wayland session
        env = dict(os.environ)
        if "WAYLAND_DISPLAY" in env:
            env["XDG_SESSION_TYPE"] = "wayland"
            env["OZONE_PLATFORM"] = "wayland"
            env["ELECTRON_OZONE_PLATFORM_HINT"] = "wayland"
            env["CHROME_OZONE_PLATFORM_HINT"] = "wayland"
            # Prevent leaking host WSLg X11 display into nested compositor
            env.pop("DISPLAY", None)
            if isinstance(target_exec, str):
                lower_target = target_stripped.lower()
                if any(b in lower_target for b in ("chrome", "chromium", "brave", "edge", "electron", "code")):
                    if "--ozone-platform" not in target_stripped:
                        target_exec = f"{target_stripped} --ozone-platform=wayland --enable-features=WaylandWindowDecorations"

        if as_admin:
            return self._launch_elevated(target_exec, env=env)

        try:
            subprocess.Popen(target_exec, shell=True, env=env, start_new_session=True)
            return True
        except Exception as e:
            logger.error(f"Failed to launch '{target_exec}': {e}")
            return False

    def _launch_elevated(self, command, env: dict = None) -> bool:
        """Launches command with elevated privileges (sudo/pkexec on Linux, runas on Windows)."""
        try:
            if sys.platform.startswith("win"):
                # Windows: use ShellExecuteW with runas verb
                import ctypes

                if isinstance(command, list):
                    # For list: first element is executable, rest are args
                    exe = command[0]
                    args = " ".join(f'"{c}"' if " " in c else c for c in command[1:])
                    # If exe is python, use sys.executable
                    ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, None, 1)
                    return int(ret) > 32
                else:
                    # String command - use cmd /c
                    ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", f'/c {command}', None, 1)
                    return int(ret) > 32
            else:
                # Linux: try sudo -E or pkexec, specialized for terminal emulators and GUI apps
                import shutil
                import shlex

                launch_env = dict(env or os.environ)
                launch_env["VITRE_ADMIN"] = "1"
                launch_env["ARTAN_ADMIN"] = "1"

                # Parse binary name to identify terminal emulators
                if isinstance(command, list):
                    cmd_parts = list(command)
                    cmd_str = " ".join(command)
                else:
                    cmd_str = command
                    try:
                        cmd_parts = shlex.split(cmd_str, posix=True)
                    except Exception:
                        cmd_parts = cmd_str.split()

                bin_name = Path(cmd_parts[0]).name.lower() if cmd_parts else ""

                # Terminal emulators: launch with interactive root shell
                terminals_e = {"foot", "alacritty", "xterm", "kitty", "konsole", "rxvt", "urxvt"}
                terminals_dash_dash = {"gnome-terminal", "mate-terminal"}
                terminals_e_quoted = {"xfce4-terminal", "terminator", "tilix"}

                if bin_name in terminals_e:
                    elevated_cmd = [cmd_parts[0]] + cmd_parts[1:] + ["-e", "sudo", "-s"]
                    subprocess.Popen(elevated_cmd, env=launch_env, start_new_session=True)
                    return True
                elif bin_name in terminals_dash_dash:
                    elevated_cmd = [cmd_parts[0]] + cmd_parts[1:] + ["--", "sudo", "-s"]
                    subprocess.Popen(elevated_cmd, env=launch_env, start_new_session=True)
                    return True
                elif bin_name in terminals_e_quoted:
                    elevated_cmd = [cmd_parts[0]] + cmd_parts[1:] + ["-e", "sudo -s"]
                    subprocess.Popen(elevated_cmd, env=launch_env, start_new_session=True)
                    return True
                elif bin_name == "wezterm":
                    elevated_cmd = ["wezterm", "start", "--", "sudo", "-s"]
                    subprocess.Popen(elevated_cmd, env=launch_env, start_new_session=True)
                    return True

                # General Linux GUI & CLI applications:
                # Use sudo -E to preserve Wayland/X11 environment and display variables
                if shutil.which("sudo"):
                    try:
                        if isinstance(command, list):
                            sudo_cmd = ["sudo", "-E"] + command
                            subprocess.Popen(sudo_cmd, env=launch_env, start_new_session=True)
                        else:
                            sudo_cmd = f"sudo -E {cmd_str}"
                            subprocess.Popen(sudo_cmd, shell=True, env=launch_env, start_new_session=True)
                        return True
                    except Exception as e:
                        logger.warning(f"sudo -E launch failed: {e}")

                # Prefer pkexec for GUI polkit dialog fallback
                if shutil.which("pkexec"):
                    try:
                        if isinstance(command, list):
                            pk_cmd = ["pkexec"] + command
                        else:
                            pk_cmd = f"pkexec {cmd_str}"
                        subprocess.Popen(pk_cmd, shell=isinstance(command, str), env=launch_env, start_new_session=True)
                        return True
                    except Exception:
                        pass

                # Last resort: try direct
                if isinstance(command, list):
                    subprocess.Popen(command, shell=False, env=launch_env, start_new_session=True)
                else:
                    subprocess.Popen(command, shell=True, env=launch_env, start_new_session=True)
                return True
        except Exception as e:
            logger.error(f"Elevated launch failed for '{command}': {e}")
            try:
                # Fallback to normal launch
                if isinstance(command, list):
                    subprocess.Popen(command, start_new_session=True)
                else:
                    subprocess.Popen(command, shell=True, start_new_session=True)
                return True
            except Exception:
                return False


apps_manager = AppsManager()
