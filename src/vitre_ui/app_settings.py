# -*- coding: utf-8 -*-
"""
Vitre UI - Application Settings Manager (AppSettings)
Provides lightweight, persistent JSON configuration for native Vitre applications.
Saved under ~/.config/artan/apps/<app_id>/settings.json (or standard platform config path).
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from PySide6.QtCore import QObject, Signal


def get_default_config_dir(app_id: str) -> Path:
    """Returns standard config directory for the application."""
    if sys.platform == "win32":
        app_data = os.environ.get("APPDATA")
        if app_data:
            base_dir = Path(app_data) / "ArtanOS" / "apps"
        else:
            base_dir = Path.home() / ".config" / "artan" / "apps"
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        if xdg_config:
            base_dir = Path(xdg_config) / "artan" / "apps"
        else:
            base_dir = Path.home() / ".config" / "artan" / "apps"

    app_dir = base_dir / app_id
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


class AppSettings(QObject):
    """
    Persistent application settings manager for Vitre applications.
    Emits setting_changed(key, value) whenever a setting is updated.
    """
    setting_changed = Signal(str, object)

    def __init__(self, app_id: str, default_values: Optional[Dict[str, Any]] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.app_id = app_id or "vitre-app"
        self._defaults: Dict[str, Any] = default_values.copy() if default_values else {}
        self._data: Dict[str, Any] = {}
        self._config_dir = get_default_config_dir(self.app_id)
        self._config_file = self._config_dir / "settings.json"
        self.load()

    @property
    def config_path(self) -> Path:
        return self._config_file

    def load(self) -> None:
        """Loads settings from disk, applying defaults for missing keys."""
        self._data = self._defaults.copy()
        if self._config_file.is_file():
            try:
                with open(self._config_file, "r", encoding="utf-8") as f:
                    disk_data = json.load(f)
                    if isinstance(disk_data, dict):
                        self._data.update(disk_data)
            except Exception as e:
                print(f"[AppSettings] Error loading {self._config_file}: {e}", file=sys.stderr)

    def save(self) -> bool:
        """Saves current settings to disk."""
        try:
            temp_file = self._config_file.with_suffix(".tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            temp_file.replace(self._config_file)
            return True
        except Exception as e:
            print(f"[AppSettings] Error saving {self._config_file}: {e}", file=sys.stderr)
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieves a setting value, falling back to provided default or preset default."""
        if key in self._data:
            return self._data[key]
        if default is not None:
            return default
        return self._defaults.get(key, None)

    def set(self, key: str, value: Any, auto_save: bool = True) -> None:
        """Sets a setting value, notifies listeners, and optionally auto-saves."""
        old_value = self._data.get(key)
        if old_value != value:
            self._data[key] = value
            self.setting_changed.emit(key, value)
            if auto_save:
                self.save()

    def remove(self, key: str, auto_save: bool = True) -> None:
        """Removes a key from settings."""
        if key in self._data:
            del self._data[key]
            self.setting_changed.emit(key, None)
            if auto_save:
                self.save()

    def contains(self, key: str) -> bool:
        """Checks if key exists in settings."""
        return key in self._data

    def all(self) -> Dict[str, Any]:
        """Returns a copy of all settings."""
        return self._data.copy()

    def reset_to_defaults(self, auto_save: bool = True) -> None:
        """Resets all settings back to default values."""
        self._data = self._defaults.copy()
        if auto_save:
            self.save()

    def __getitem__(self, key: str) -> Any:
        return self.get(key)

    def __setitem__(self, key: str, value: Any) -> None:
        self.set(key, value)

    def __contains__(self, key: str) -> bool:
        return self.contains(key)
