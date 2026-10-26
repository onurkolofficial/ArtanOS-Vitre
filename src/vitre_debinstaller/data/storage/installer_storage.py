# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Storage Layer (DebInstallerStorage)
Manages user preferences, installation flags, and recent package history with atomic JSON persistence.
"""

import os
import json
import tempfile
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

from src.vitre_debinstaller.core.constants import DEFAULT_CONFIG


class DebInstallerStorage:
    """
    Persistent storage and preference manager for Vitre Package Installer.
    Supports atomic saving, event subscription, and custom config paths.
    """

    def __init__(self, config_path: Optional[Path] = None):
        if config_path is not None:
            self._config_file = Path(config_path)
            self._config_dir = self._config_file.parent
        else:
            self._config_dir = Path.home() / ".config" / "vitre"
            self._config_file = self._config_dir / "debinstaller.json"

        self._data: Dict[str, Any] = dict(DEFAULT_CONFIG)
        self._subscribers: List[Callable[[str, Any], None]] = []
        self.load()

    @property
    def config_file(self) -> Path:
        return self._config_file

    def load(self) -> Dict[str, Any]:
        """Loads configuration from JSON file or initializes defaults."""
        try:
            if self._config_file.exists():
                with open(self._config_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        for k, v in loaded.items():
                            self._data[k] = v
            else:
                self.save()
        except Exception:
            pass
        return self._data

    def save(self) -> bool:
        """Saves current configuration to JSON file atomically."""
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            tmp_fd, tmp_path = tempfile.mkstemp(
                dir=str(self._config_dir),
                prefix="deb_cfg_",
                suffix=".tmp"
            )
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=4, ensure_ascii=False)

            os.replace(tmp_path, str(self._config_file))
            return True
        except Exception:
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieves a configuration value."""
        return self._data.get(key, default if default is not None else DEFAULT_CONFIG.get(key))

    def set(self, key: str, value: Any, auto_save: bool = True) -> None:
        """Updates a configuration setting and notifies subscribers."""
        old_val = self._data.get(key)
        self._data[key] = value
        if auto_save:
            self.save()
        if old_val != value:
            self._notify(key, value)

    def update(self, mapping: Dict[str, Any], auto_save: bool = True) -> None:
        """Updates multiple configuration settings in batch."""
        changed: List[tuple] = []
        for k, v in mapping.items():
            if self._data.get(k) != v:
                self._data[k] = v
                changed.append((k, v))
        if auto_save:
            self.save()
        for k, v in changed:
            self._notify(k, v)

    def subscribe(self, callback: Callable[[str, Any], None]) -> None:
        """Subscribes a listener to preference change events."""
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[str, Any], None]) -> None:
        """Removes a registered preference change listener."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def _notify(self, key: str, value: Any) -> None:
        """Dispatches change notifications to all active subscribers."""
        for cb in list(self._subscribers):
            try:
                cb(key, value)
            except Exception:
                pass

    def add_recent_package(self, path: Path, auto_save: bool = True) -> None:
        """Prepends a package path to recent history, removing duplicates."""
        str_path = str(Path(path).resolve())
        recent = list(self.get("recent_packages", []))
        if str_path in recent:
            recent.remove(str_path)
        recent.insert(0, str_path)
        max_items = int(self.get("max_recent_packages", 10))
        recent = recent[:max_items]
        self.set("recent_packages", recent, auto_save=auto_save)

    def clear_recent_packages(self, auto_save: bool = True) -> None:
        """Clears package opening history."""
        self.set("recent_packages", [], auto_save=auto_save)

    def reset_to_defaults(self, auto_save: bool = True) -> None:
        """Restores default application preferences."""
        self._data = dict(DEFAULT_CONFIG)
        if auto_save:
            self.save()
        self._notify("__reset__", self._data)


# Global singleton instance
deb_installer_storage = DebInstallerStorage()
