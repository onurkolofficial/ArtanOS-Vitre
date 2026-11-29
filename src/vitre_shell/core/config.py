"""
Vitre Desktop Environment - Configuration Manager
Handles user preferences, live reloading, and default values.
"""

import json
import os
import copy
from pathlib import Path
from typing import Any, Dict, Callable, List

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent.parent / "config" / "vitre-default-config.json"
USER_CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "vitre"
USER_CONFIG_FILE = USER_CONFIG_DIR / "config.json"


class ConfigManager:
    """Singleton configuration manager with observer pattern for live UI updates."""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._config: Dict[str, Any] = {}
        self._observers: List[Callable[[str, Any], None]] = []
        self._last_mtime: float = 0.0
        self._watcher = None
        self._poll_timer = None
        self.load()

    def get_default_config(self) -> Dict[str, Any]:
        if DEFAULT_CONFIG_PATH.exists():
            try:
                with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[Config] Error reading default config: {e}")
        return {
            "version": "1.0.0.202611",
            "theme": {
                "mode": "dark",
                "accentColor": "#3b82f6",
                "accentGradientStart": "#2563eb",
                "accentGradientEnd": "#4f46e5",
                "backgroundColor": "#000000",
                "surfaceBorder": "rgba(255, 255, 255, 0.12)",
                "textColor": "#ffffff",
                "textSecondary": "#a1a1aa",
                "fontFamily": "Inter, Ubuntu, Cantarell, sans-serif",
                "blurEnabled": True,
                "blurBackend": "auto",
                "backdropHighlight": "subtle",
                "borderRadius": 6,
                "iconTheme": "vitre-default"
            },
            "desktop": {
                "iconSize": 44,
                "showHome": True,
                "showTrash": True
            },
            "panel": {
                "mode": "dual",
                "height": 50,
                "topFloating": True,
                "dockWidth": "full",
                "dockFloating": True,
                "appAlign": "center",
                "panelPos": "center",
                "margin": 6,
                "opacity": 0.9,
                "showClock": True,
                "clockFormat": "24h",
                "showSeconds": False,
                "showWorkspaces": True,
                "hideWorkspaces": False,
                "showBattery": True,
                "showNetwork": True,
                "showVolume": True,
                "showNotifications": True,
                "showGpuPill": True,
                "showMailPill": True,
                "showTrayGrid": True
            },
            "dock": {
                "enabled": True,
                "position": "bottom",
                "size": 52,
                "magnification": False,
                "autoHide": False,
                "pinnedApps": [
                    "vitre-files.desktop",
                    "vitre-terminal.desktop",
                    "vitre-store.desktop",
                    "vitre-settings.desktop",
                    "vitre-sysman.desktop",
                    "firefox.desktop"
                ]
            },
            "wallpaper": {
                "current": "wallpaper_3.jpg",
                "mode": "fill",
                "slideshow": False,
                "slideshowIntervalMinutes": 15,
                "blurOnWorkspaceOverview": True,
                "blurIntensity": "high"
            },
            "launcher": {
                "style": "grid",
                "view": "grid",
                "iconSize": "large",
                "listGroup": "alphabet",
                "fullscreen": False,
                "columns": 4,
                "recentAppsLimit": 8,
                "hotkey": "Super"
            },
            "notifications": {
                "enabled": True,
                "soundEnabled": True,
                "timeoutMs": 5000,
                "position": "top-right",
                "maxVisible": 4,
                "fullscreen": False,
                "allEvents": False
            },
            "quickSettings": {
                "fullscreen": False,
                "columns": 2
            },
            "workspaces": {
                "count": 4,
                "active": 0,
                "names": ["1", "2", "3", "4"],
                "saved_state": {}
            }
        }

    def load(self) -> None:
        defaults = self.get_default_config()
        if USER_CONFIG_FILE.exists():
            try:
                self._last_mtime = USER_CONFIG_FILE.stat().st_mtime
                with open(USER_CONFIG_FILE, "r", encoding="utf-8") as f:
                    user_data = json.load(f)
                self._config = self._deep_merge(defaults, user_data)
            except Exception as e:
                print(f"[Config] Error loading user config, falling back to defaults: {e}")
                self._config = copy.deepcopy(defaults)
        else:
            self._config = copy.deepcopy(defaults)
        self._last_disk_config = copy.deepcopy(self._config)

    def check_for_external_changes(self) -> bool:
        """Checks if config file was modified externally on disk, reloads and notifies observers."""
        self._setup_watcher()
        if not USER_CONFIG_FILE.exists():
            return False
        try:
            mtime = USER_CONFIG_FILE.stat().st_mtime
            if mtime != self._last_mtime:
                old_config = copy.deepcopy(self._config)
                self.load()
                self._in_notify_diff = True
                try:
                    self._notify_diff(old_config, self._config)
                finally:
                    self._in_notify_diff = False
                return True
        except Exception as e:
            print(f"[Config] Error checking file mtime: {e}")
        return False

    def _notify_diff(self, old_dict: dict, new_dict: dict, prefix: str = ""):
        all_keys = sorted(
            set(old_dict.keys()) | set(new_dict.keys()),
            key=lambda x: (0 if x == "wallpaper" else 1, str(x)),
        )
        for k in all_keys:
            key_path = f"{prefix}.{k}" if prefix else k
            old_val = old_dict.get(k)
            new_val = new_dict.get(k)
            if isinstance(old_val, dict) and isinstance(new_val, dict):
                self._notify_diff(old_val, new_val, key_path)
            elif old_val != new_val:
                self._notify(key_path, new_val)

    def save(self) -> bool:
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(USER_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            if USER_CONFIG_FILE.exists():
                self._last_mtime = USER_CONFIG_FILE.stat().st_mtime
            self._last_disk_config = copy.deepcopy(self._config)
            return True
        except Exception as e:
            print(f"[Config] Failed to save config: {e}")
            return False

    def get(self, key_path: str, default: Any = None) -> Any:
        keys = key_path.split(".")
        val = self._config
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                return default
        return val

    def _merge_external_disk_changes(self) -> None:
        """Merges only keys that changed on disk since our last load/save into self._config."""
        if not USER_CONFIG_FILE.exists():
            return
        try:
            disk_mtime = USER_CONFIG_FILE.stat().st_mtime
            if disk_mtime == self._last_mtime:
                return
            with open(USER_CONFIG_FILE, "r", encoding="utf-8") as f:
                user_data = json.load(f)
            disk_full = self._deep_merge(self.get_default_config(), user_data)
            base_disk = getattr(self, "_last_disk_config", None) or {}
            changed_entries: List[tuple] = []

            def _collect_disk_diffs(old_d: dict, new_d: dict, target_d: dict, prefix: str = ""):
                for k, new_v in new_d.items():
                    # Locale changes are handled explicitly via set_language(),
                    # not via config merge, to avoid spurious "Dil değişti"
                    # notifications when unrelated settings (e.g. night light)
                    # trigger config.save() + disk re-read.
                    if k == "locale":
                        continue
                    kp = f"{prefix}.{k}" if prefix else k
                    old_v = old_d.get(k) if isinstance(old_d, dict) else None
                    if isinstance(new_v, dict) and isinstance(old_v, dict):
                        if k not in target_d or not isinstance(target_d.get(k), dict):
                            target_d[k] = {}
                        _collect_disk_diffs(old_v, new_v, target_d[k], kp)
                    elif old_v != new_v:
                        target_d[k] = copy.deepcopy(new_v)
                        changed_entries.append((kp, new_v))

            _collect_disk_diffs(base_disk, disk_full, self._config)
            self._last_mtime = disk_mtime
            self._last_disk_config = copy.deepcopy(disk_full)
            for kp, val in sorted(changed_entries, key=lambda item: (0 if item[0].startswith("wallpaper.") else 1, item[0])):
                self._notify(kp, val)
        except Exception:
            pass

    def set(self, key_path: str, value: Any, auto_save: bool = True) -> None:
        self._setup_watcher()
        # Before mutating and saving to disk, merge any external changes written
        # by other processes (e.g. wallpaper changed in Settings/Photos while
        # Shell saves panel/shortcut state, or vice versa) so we never clobber
        # another process's changes with stale in-memory values.
        if auto_save and not getattr(self, "_in_notify_diff", False):
            self._merge_external_disk_changes()
        keys = key_path.split(".")
        d = self._config
        for k in keys[:-1]:
            if k not in d or not isinstance(d[k], dict):
                d[k] = {}
            d = d[k]
        d[keys[-1]] = value
        self._notify(key_path, value)
        if auto_save:
            self.save()

    def _setup_watcher(self):
        if getattr(self, "_watcher", None) is not None:
            return
        try:
            from PySide6.QtCore import QFileSystemWatcher, QTimer, QCoreApplication
            if not QCoreApplication.instance():
                return
            watcher = QFileSystemWatcher()
            if USER_CONFIG_FILE.exists():
                watcher.addPath(str(USER_CONFIG_FILE))
            if USER_CONFIG_DIR.exists():
                watcher.addPath(str(USER_CONFIG_DIR))
            watcher.fileChanged.connect(self._on_file_changed)
            watcher.directoryChanged.connect(self._on_file_changed)
            self._watcher = watcher

            poll_timer = QTimer()
            poll_timer.setInterval(400)
            poll_timer.timeout.connect(self.check_for_external_changes)
            poll_timer.start()
            self._poll_timer = poll_timer
        except Exception:
            pass

    def _on_file_changed(self, path: str):
        if getattr(self, "_watcher", None) and USER_CONFIG_FILE.exists():
            if str(USER_CONFIG_FILE) not in self._watcher.files():
                self._watcher.addPath(str(USER_CONFIG_FILE))
        self.check_for_external_changes()

    def subscribe(self, callback: Callable[[str, Any], None]) -> None:
        if callback not in self._observers:
            self._observers.append(callback)
        self._setup_watcher()

    def unsubscribe(self, callback: Callable[[str, Any], None]) -> None:
        if callback in self._observers:
            self._observers.remove(callback)

    def _notify(self, key_path: str, value: Any) -> None:
        for obs in list(self._observers):
            try:
                obs(key_path, value)
            except Exception as e:
                print(f"[Config] Observer error for '{key_path}': {e}")

    def _deep_merge(self, base: dict, override: dict) -> dict:
        result = copy.deepcopy(base)
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = self._deep_merge(result[k], v)
            else:
                result[k] = copy.deepcopy(v)
        return result


config = ConfigManager()

