"""
Vitre Desktop Environment - Configuration Manager
Handles user preferences, live reloading, and default values.

The Shell, Settings and the standalone apps all edit the same JSON file from
separate processes.  Two rules keep those edits from eating each other:

  * the file is replaced atomically (write a temp file, then ``os.replace``),
    so a reader can never observe a truncated document and fall back to the
    defaults;
  * every read-modify-write cycle merges changes other processes wrote since
    our last snapshot, guarded by an inter-process lock.

The previous implementation keyed all of this on ``st_mtime``.  Coarse
timestamp resolution (FAT/exFAT USB sticks round to two seconds) made two
quick writes look identical, so one process silently saved its stale
``wallpaper.current`` over the other's choice.
"""

import json
import os
import copy
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Callable, List

try:  # POSIX only; Windows falls back to the in-process lock.
    import fcntl
except Exception:  # pragma: no cover - Windows
    fcntl = None

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent.parent / "config" / "vitre-default-config.json"
USER_CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "vitre"
USER_CONFIG_FILE = USER_CONFIG_DIR / "config.json"
USER_CONFIG_LOCK_FILE = USER_CONFIG_DIR / "config.lock"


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
        # Last configuration we know was on disk, plus its canonical form.
        # Content comparison is immune to coarse mtime resolution.
        self._last_disk_config: Dict[str, Any] = {}
        self._last_disk_json: str = ""
        self._watcher = None
        self._poll_timer = None
        self._in_notify_diff = False
        self._in_set = False
        # Re-entrant in-process lock + optional OS-level lock shared by the
        # Shell, Settings, Photos, etc.
        self._io_lock = threading.RLock()
        self._lock_depth = 0
        self._lock_handle = None
        self.load()

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _canonical(value: Any) -> str:
        try:
            return json.dumps(value, sort_keys=True, ensure_ascii=False)
        except Exception:
            return repr(value)

    @contextmanager
    def _exclusive_io(self):
        """Serialises read-modify-write cycles across threads and processes."""
        with self._io_lock:
            first = self._lock_depth == 0
            if first:
                self._acquire_os_lock()
            self._lock_depth += 1
            try:
                yield
            finally:
                self._lock_depth -= 1
                if first:
                    self._release_os_lock()

    def _acquire_os_lock(self):
        if fcntl is None:
            return
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            handle = open(USER_CONFIG_LOCK_FILE, "a+")
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            self._lock_handle = handle
        except Exception:
            self._lock_handle = None

    def _release_os_lock(self):
        handle = self._lock_handle
        self._lock_handle = None
        if handle is None:
            return
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            handle.close()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Defaults / loading
    # ------------------------------------------------------------------
    def get_default_config(self) -> Dict[str, Any]:
        if DEFAULT_CONFIG_PATH.exists():
            try:
                with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[Config] Error reading default config: {e}")
        return {
            "version": "1.0.0.202612",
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

    def load(self) -> bool:
        """Reads the config from disk.

        Returns ``True`` when the file was read, ``False`` when it was
        unreadable and the previous in-memory configuration was kept.  A
        transient parse error (another process was mid-save) must never wipe
        the user's settings back to the defaults.
        """
        defaults = self.get_default_config()
        user_data = None
        read_ok = False
        if USER_CONFIG_FILE.exists():
            try:
                self._last_mtime = USER_CONFIG_FILE.stat().st_mtime
                with open(USER_CONFIG_FILE, "r", encoding="utf-8") as f:
                    user_data = json.load(f)
                if isinstance(user_data, dict):
                    read_ok = True
                else:
                    print("[Config] User config is not a JSON object; keeping current settings")
                    if self._config:
                        return False
            except Exception as e:
                print(f"[Config] Error loading user config: {e}")
                if self._config:
                    # Keep the last known-good configuration.  A later poll
                    # will retry once the writer has finished.
                    return False

        if read_ok:
            self._config = self._deep_merge(defaults, user_data)
        else:
            self._config = copy.deepcopy(defaults)
        self._last_disk_config = copy.deepcopy(self._config)
        self._last_disk_json = self._canonical(self._config)
        return True

    def check_for_external_changes(self) -> bool:
        """Applies changes other processes wrote to the config file.

        The comparison is content based, not mtime based: FAT/exFAT USB
        sticks round timestamps to two seconds, so two quick writes used to be
        indistinguishable and the second process silently kept stale values.

        Only the keys that actually differ on disk are merged into the
        in-memory document, so this can never wipe keys this process set but
        has not written yet.
        """
        self._setup_watcher()
        with self._exclusive_io():
            changed = self._merge_external_disk_changes(
                notify=False, include_locale=True
            )
        # Notify outside the lock: observers may run animations, reload the
        # wallpaper, or save again, and none of that should hold the lock.
        self._notify_changed_entries(changed)
        return bool(changed)

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    def _write_config_locked(self) -> bool:
        """Atomically writes ``self._config`` to disk (caller holds the lock)."""
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(
                prefix=".config.", suffix=".tmp", dir=str(USER_CONFIG_DIR)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self._config, f, indent=2, ensure_ascii=False)
                    f.flush()
                # os.replace is atomic on POSIX and on Windows (same volume).
                last_error = None
                for attempt in range(6):
                    try:
                        os.replace(tmp_path, USER_CONFIG_FILE)
                        last_error = None
                        break
                    except OSError as exc:
                        last_error = exc
                        time.sleep(0.02 * (attempt + 1))
                if last_error is not None:
                    raise last_error
            finally:
                try:
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
                except Exception:
                    pass

            try:
                self._last_mtime = USER_CONFIG_FILE.stat().st_mtime
            except Exception:
                pass
            self._last_disk_config = copy.deepcopy(self._config)
            self._last_disk_json = self._canonical(self._config)
            return True
        except Exception as e:
            print(f"[Config] Failed to save config: {e}")
            return False

    def save(self) -> bool:
        pending: List[tuple] = []
        with self._exclusive_io():
            # A direct save() (many shell components call set() + save())
            # must not overwrite a wallpaper/theme another process just wrote.
            if not self._in_notify_diff and not self._in_set:
                pending = self._merge_external_disk_changes(notify=False)
            ok = self._write_config_locked()
        # Notify after releasing the inter-process lock: observers may run
        # animations or wallpaper work that must not block other processes.
        self._notify_changed_entries(pending)
        return ok

    def get(self, key_path: str, default: Any = None) -> Any:
        keys = key_path.split(".")
        val = self._config
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                return default
        return val

    def _merge_external_disk_changes(
        self, notify: bool = True, include_locale: bool = False
    ) -> List[tuple]:
        """Merges only keys that changed on disk since our last load/save into self._config.

        ``include_locale`` is used by the watcher path so a language selected
        in Settings reaches every running Vitre app.  The read-modify-write
        path keeps locale out of the notification diff to avoid re-emitting a
        "language changed" event for unrelated saves; it still copies the
        value so a later save cannot revert the user's choice.
        """
        if not USER_CONFIG_FILE.exists():
            return []
        try:
            text = USER_CONFIG_FILE.read_text(encoding="utf-8")
        except Exception:
            return []
        try:
            user_data = json.loads(text)
            if not isinstance(user_data, dict):
                return []
            disk_full = self._deep_merge(self.get_default_config(), user_data)
        except Exception:
            # Another process is mid-write.  Never merge a partial document.
            return []

        disk_json = self._canonical(disk_full)
        if disk_json == self._last_disk_json:
            return []

        base_disk = getattr(self, "_last_disk_config", None) or {}
        changed_entries: List[tuple] = []

        def _collect_disk_diffs(old_d: dict, new_d: dict, target_d: dict, prefix: str = ""):
            for k, new_v in new_d.items():
                kp = f"{prefix}.{k}" if prefix else k
                old_v = old_d.get(k) if isinstance(old_d, dict) else None
                if isinstance(new_v, dict) and isinstance(old_v, dict):
                    if k not in target_d or not isinstance(target_d.get(k), dict):
                        target_d[k] = {}
                    _collect_disk_diffs(old_v, new_v, target_d[k], kp)
                elif old_v != new_v:
                    target_d[k] = copy.deepcopy(new_v)
                    if include_locale or k != "locale":
                        changed_entries.append((kp, new_v))

        _collect_disk_diffs(base_disk, disk_full, self._config)
        try:
            self._last_mtime = USER_CONFIG_FILE.stat().st_mtime
        except Exception:
            pass
        self._last_disk_config = copy.deepcopy(disk_full)
        self._last_disk_json = disk_json
        if notify and changed_entries:
            self._notify_changed_entries(changed_entries)
        return changed_entries

    def _notify_changed_entries(self, changed_entries: List[tuple]) -> None:
        if not changed_entries:
            return
        self._in_notify_diff = True
        try:
            for kp, val in sorted(
                changed_entries,
                key=lambda item: (0 if item[0].startswith("wallpaper.") else 1, item[0]),
            ):
                self._notify(kp, val)
        finally:
            self._in_notify_diff = False

    def set(self, key_path: str, value: Any, auto_save: bool = True) -> None:
        self._setup_watcher()
        pending: List[tuple] = []
        with self._exclusive_io():
            # Before mutating and saving to disk, merge any external changes
            # written by other processes (e.g. wallpaper changed in
            # Settings/Photos while Shell saves panel/shortcut state, or vice
            # versa) so we never clobber another process's changes with stale
            # in-memory values.
            if auto_save and not getattr(self, "_in_notify_diff", False):
                pending = self._merge_external_disk_changes(notify=False)
            keys = key_path.split(".")
            d = self._config
            for k in keys[:-1]:
                if k not in d or not isinstance(d[k], dict):
                    d[k] = {}
                d = d[k]
            d[keys[-1]] = value
            if auto_save:
                self._write_config_locked()
        # Notify outside the inter-process lock so slow observers (theme
        # wave animation, wallpaper decoding) cannot block other processes.
        self._notify_changed_entries(pending)
        self._in_set = True
        try:
            self._notify(key_path, value)
        finally:
            self._in_set = False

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
