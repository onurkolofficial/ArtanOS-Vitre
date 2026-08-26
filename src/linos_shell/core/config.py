"""
LinOS Desktop Environment - Configuration Manager
Handles user preferences, live reloading, and default values.
"""

import json
import os
import copy
from pathlib import Path
from typing import Any, Dict, Callable, List

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent.parent / "config" / "linos-default-config.json"
USER_CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linos"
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
        self.load()

    def get_default_config(self) -> Dict[str, Any]:
        if DEFAULT_CONFIG_PATH.exists():
            try:
                with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[Config] Error reading default config: {e}")
        return {
            "version": "1.0.0",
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
                "borderRadius": 6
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
                "showWorkspaces": True,
                "showBattery": True,
                "showNetwork": True,
                "showVolume": True,
                "showNotifications": True
            },
            "dock": {
                "enabled": True,
                "position": "bottom",
                "size": 52,
                "magnification": False,
                "autoHide": False,
                "pinnedApps": [
                    "org.gnome.Nautilus.desktop",
                    "linos-terminal.desktop",
                    "linos-store.desktop",
                    "linos-settings.desktop",
                    "org.gnome.SystemMonitor.desktop",
                    "firefox.desktop"
                ]
            },
            "wallpaper": {
                "current": "wallpaper_3.jpg",
                "mode": "fill",
                "slideshow": False,
                "slideshowIntervalMinutes": 15,
                "blurOnWorkspaceOverview": True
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
                "maxVisible": 4
            }
        }

    def load(self) -> None:
        defaults = self.get_default_config()
        if USER_CONFIG_FILE.exists():
            try:
                with open(USER_CONFIG_FILE, "r", encoding="utf-8") as f:
                    user_data = json.load(f)
                self._config = self._deep_merge(defaults, user_data)
            except Exception as e:
                print(f"[Config] Error loading user config, falling back to defaults: {e}")
                self._config = copy.deepcopy(defaults)
        else:
            self._config = copy.deepcopy(defaults)

    def save(self) -> bool:
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(USER_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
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

    def set(self, key_path: str, value: Any, auto_save: bool = True) -> None:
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

    def subscribe(self, callback: Callable[[str, Any], None]) -> None:
        if callback not in self._observers:
            self._observers.append(callback)

    def unsubscribe(self, callback: Callable[[str, Any], None]) -> None:
        if callback in self._observers:
            self._observers.remove(callback)

    def _notify(self, key_path: str, value: Any) -> None:
        for obs in self._observers:
            try:
                obs(key_path, value)
            except Exception as e:
                print(f"[Config] Observer error: {e}")

    def _deep_merge(self, base: dict, override: dict) -> dict:
        result = copy.deepcopy(base)
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = self._deep_merge(result[k], v)
            else:
                result[k] = copy.deepcopy(v)
        return result


config = ConfigManager()
