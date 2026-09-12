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
            # Enforce deduplication: ensure only one Settings app entry exists
            settings_found = False
            deduped = {}
            for app_id, app in apps_dict.items():
                if app_id == "vitre-settings" or app.get("exec") == "vitre-settings" or app.get("name") == _("Settings"):
                    if settings_found:
                        continue
                    settings_found = True
                    deduped["vitre-settings"] = app
                else:
                    deduped[app_id] = app
            self._apps = sorted(list(deduped.values()), key=lambda x: x["name"].lower())

        cats = set()
        for app in self._apps:
            cats.add(app.get("category_display", _("Utility")))
        self._categories = [ALL] + sorted(list(cats))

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

        # 1. Filter out session components, window managers, compositors, obsolete linos entries, and hidden entries
        if (
            nodisplay
            or stem_lower in ("vitre-session", "session", "openbox", "picom", "compton", "obconf")
            or any(k in stem_lower for k in ("openbox", "obconf", "picom", "compton", "linos"))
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

        # Multilingual Name: Name[tr], Name[de], Name[fr], fallback to Name
        name = entry.get(f"Name[{lang}]", entry.get("Name", path.stem))
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
        }
        app_id = path.stem
        if stem_lower in system_app_names:
            name = system_app_names[stem_lower]
        elif name in ("LinOS Ayarlar", "LinOS Settings", "Vitre Ayarlar", "Vitre Settings") or ("linos" in name.lower() and "ayarlar" in name.lower()):
            name = _("Settings")
            app_id = "vitre-settings"

        # CLI / Terminal apps (e.g. Vim, Nano, Htop) must be run inside a terminal emulator
        terminal = entry.getboolean("Terminal", fallback=False)
        if terminal and exec_clean:
            if not exec_clean.startswith("vitre-terminal") and not exec_clean.startswith("x-terminal-emulator"):
                exec_clean = f"vitre-terminal -e {exec_clean}"

        icon = entry.get("Icon", "application-x-executable")
        comment = entry.get(f"Comment[{lang}]", entry.get("Comment", ""))
        system_app_comments = {
            "vitre-files": _("Manage, search, and organize files and folders"),
            "vitre-terminal": _("Modern and tabbed Artan Linux terminal emulator"),
            "vitre-settings": _("System, desktop, network, and hardware control center"),
            "vitre-store": _("Application package installer and store"),
        }
        if stem_lower in system_app_comments or app_id == "vitre-settings":
            comment = system_app_comments.get(stem_lower, _("System, desktop, network, and hardware control center"))

        cat_key = "Utilities"
        for c in categories_raw:
            if c in CATEGORY_KEY_MAP:
                cat_key = CATEGORY_KEY_MAP[c]
                break

        return {
            "id": app_id,
            "name": name,
            "exec": exec_clean,
            "icon": icon,
            "comment": comment,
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
            "uninstall", "help", "readme", "documentation", "settings", "ayarlar",
            "openbox", "obconf", "picom", "compton", "session", "linos",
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

                # Also ignore window managers, compositors, or old linos entries
                if any(k in stem_lower for k in ("openbox", "obconf", "picom", "compton", "linos")):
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

    def launch(self, app_id_or_exec: str, as_admin: bool = False) -> bool:
        target_exec = app_id_or_exec
        for app in self._apps:
            if app["id"] == app_id_or_exec:
                target_exec = app["exec"]
                break

        if not target_exec:
            return False

        # Normalize for prefix checks (handle "vitre-terminal --working-directory ...")
        target_stripped = target_exec.strip() if isinstance(target_exec, str) else ""
        app_stripped = app_id_or_exec.strip() if isinstance(app_id_or_exec, str) else ""

        def _launch_python_script(script_rel: str, extra_args: list, elevated: bool = False) -> bool:
            script_path = PROJECT_ROOT / script_rel
            if script_path.exists():
                try:
                    base_cmd = [sys.executable, str(script_path)] + extra_args
                    if elevated:
                        return self._launch_elevated(base_cmd)
                    subprocess.Popen(
                        base_cmd,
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

        # Generic Vitre apps (vitre-files, vitre-store, etc.)
        if target_stripped.startswith("vitre-") or app_stripped.startswith("vitre-"):
            import shlex

            try:
                parts = shlex.split(target_exec, posix=True)
                app_name = parts[0] if parts else ""
                extra = parts[1:] if len(parts) > 1 else []
                # Map vitre-* to src path: vitre-files -> src/vitre_files/main.py
                if app_name.startswith("vitre-"):
                    mod = app_name.replace("-", "_")
                    script_rel = f"src/{mod}/main.py"
                    if _launch_python_script(script_rel, extra, elevated=as_admin):
                        return True
            except Exception:
                pass
            if as_admin:
                return self._launch_elevated(target_exec)

        if as_admin:
            return self._launch_elevated(target_exec)

        try:
            subprocess.Popen(target_exec, shell=True, start_new_session=True)
            return True
        except Exception as e:
            logger.error(f"Failed to launch '{target_exec}': {e}")
            return False

    def _launch_elevated(self, command) -> bool:
        """Launches command with elevated privileges (pkexec on Linux, runas on Windows)."""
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
                # Linux: try pkexec, then sudo
                import shutil

                if isinstance(command, list):
                    cmd_str = " ".join(command)
                else:
                    cmd_str = command

                # Prefer pkexec for GUI polkit dialog
                if shutil.which("pkexec"):
                    # Preserve display env for GUI
                    env_prefix = ""
                    # pkexec already handles env, but we ensure DISPLAY/XAUTHORITY
                    try:
                        # Use pkexec with env preservation
                        if isinstance(command, list):
                            pk_cmd = ["pkexec"] + command
                        else:
                            # For string, use shell
                            pk_cmd = f"pkexec {cmd_str}"
                            return subprocess.Popen(pk_cmd, shell=True, start_new_session=True) is not None
                        subprocess.Popen(pk_cmd, start_new_session=True)
                        return True
                    except Exception:
                        pass
                if shutil.which("sudo"):
                    # Fallback to sudo - will prompt in terminal if needed, but try pkttyagent
                    try:
                        if isinstance(command, list):
                            sudo_cmd = ["sudo", "-H"] + command
                        else:
                            sudo_cmd = f"sudo -H {cmd_str}"
                            return subprocess.Popen(sudo_cmd, shell=True, start_new_session=True) is not None
                        subprocess.Popen(sudo_cmd, start_new_session=True)
                        return True
                    except Exception:
                        pass
                # Last resort: try direct
                if isinstance(command, list):
                    subprocess.Popen(command, shell=False, start_new_session=True)
                else:
                    subprocess.Popen(command, shell=True, start_new_session=True)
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
