# -*- coding: utf-8 -*-
"""
Vitre Terminal - Storage Layer (TerminalStorage)
Manages user preferences, typography, themes and session persistence with atomic JSON operations.
"""

import os
import json
import tempfile
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

from src.vitre_terminal.core.constants import DEFAULT_CONFIG


class TerminalStorage:
    """
    Persistent storage and preference manager for Vitre Terminal.
    Supports atomic saving, event subscription, and custom config paths.
    """

    def __init__(self, config_path: Optional[Path] = None):
        if config_path is not None:
            self._config_file = Path(config_path)
            self._config_dir = self._config_file.parent
        else:
            self._config_dir = Path.home() / ".config" / "vitre"
            self._config_file = self._config_dir / "terminal.json"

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
                            if k == "custom_theme" and isinstance(v, dict):
                                self._data["custom_theme"].update(v)
                            else:
                                self._data[k] = v
                # Normalize legacy cursor shape
                if self._data.get("cursor_shape") == "block":
                    self._data["cursor_shape"] = "beam"
                    self.save()
            else:
                self.save()
        except Exception as err:
            pass
        return self._data

    def save(self) -> bool:
        """Saves current configuration to JSON file atomically."""
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            # Atomic write via temporary file
            tmp_fd, tmp_path = tempfile.mkstemp(dir=str(self._config_dir), prefix="term_cfg_", suffix=".tmp")
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=4, ensure_ascii=False)
            
            # Atomic replace
            os.replace(tmp_path, str(self._config_file))
            return True
        except Exception as err:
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
        """Subscribes a listener to configuration changes."""
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[str, Any], None]) -> None:
        """Removes a subscribed listener."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def _notify(self, key: str, value: Any) -> None:
        for cb in list(self._subscribers):
            try:
                cb(key, value)
            except Exception:
                pass

    # Convenience Property Accessors
    @property
    def font_family(self) -> str:
        return str(self.get("font_family"))

    @font_family.setter
    def font_family(self, val: str):
        self.set("font_family", val)

    @property
    def font_size(self) -> int:
        return int(self.get("font_size", 13))

    @font_size.setter
    def font_size(self, val: int):
        self.set("font_size", val)

    @property
    def line_height(self) -> float:
        return float(self.get("line_height", 1.2))

    @property
    def theme(self) -> str:
        return str(self.get("theme", "vitre-dark"))

    @theme.setter
    def theme(self, val: str):
        self.set("theme", val)

    @property
    def opacity(self) -> float:
        return float(self.get("opacity", 0.63))

    @opacity.setter
    def opacity(self, val: float):
        self.set("opacity", val)

    @property
    def blur_enabled(self) -> bool:
        return bool(self.get("blur_enabled", True))

    @blur_enabled.setter
    def blur_enabled(self, val: bool):
        self.set("blur_enabled", val)

    @property
    def cursor_shape(self) -> str:
        return str(self.get("cursor_shape", "beam"))

    @cursor_shape.setter
    def cursor_shape(self, val: str):
        self.set("cursor_shape", val)

    @property
    def cursor_blink(self) -> bool:
        return bool(self.get("cursor_blink", True))

    @cursor_blink.setter
    def cursor_blink(self, val: bool):
        self.set("cursor_blink", val)

    @property
    def shell(self) -> str:
        return str(self.get("shell", ""))

    @property
    def working_dir_mode(self) -> str:
        return str(self.get("working_dir_mode", "home"))

    @property
    def custom_working_dir(self) -> str:
        return str(self.get("custom_working_dir", ""))

    @property
    def scrollback_lines(self) -> int:
        return int(self.get("scrollback_lines", 10000))

    @property
    def bell_mode(self) -> str:
        return str(self.get("bell_mode", "visual"))

    @property
    def copy_on_select(self) -> bool:
        return bool(self.get("copy_on_select", False))

    @property
    def paste_on_right_click(self) -> bool:
        return bool(self.get("paste_on_right_click", False))

    @property
    def close_tab_on_exit(self) -> bool:
        return bool(self.get("close_tab_on_exit", True))

    @property
    def confirm_close_multiple_tabs(self) -> bool:
        return bool(self.get("confirm_close_multiple_tabs", True))

    @property
    def theme_name(self) -> str:
        return str(self.get("theme", "vitre-dark"))

    @property
    def custom_theme(self) -> Dict[str, Any]:
        return self.get("custom_theme", {})

    def get_resolved_shell(self) -> str:
        """Determines the shell binary path to execute."""
        import shutil
        configured = self.get("shell", "").strip()
        if configured and shutil.which(configured):
            return configured

        # Auto-detect standard shells
        if os.name != "nt":
            for shell_candidate in [
                os.environ.get("SHELL"),
                "/bin/bash",
                "/usr/bin/bash",
                "/bin/zsh",
                "/usr/bin/zsh",
                "/bin/sh"
            ]:
                if shell_candidate and os.path.exists(shell_candidate):
                    return shell_candidate
            return "/bin/sh"
        else:
            # Windows: powershell or cmd
            for shell_candidate in ["pwsh.exe", "powershell.exe", "cmd.exe"]:
                path = shutil.which(shell_candidate)
                if path:
                    return path
            return "powershell.exe"

    def get_resolved_working_dir(self, last_dir: str = None) -> str:
        """Resolves the initial working directory."""
        mode = self.get("working_dir_mode", "home")
        if mode == "last" and last_dir and os.path.exists(last_dir):
            return last_dir
        if mode == "custom":
            custom = self.get("custom_working_dir", "").strip()
            if custom and os.path.exists(custom):
                return custom
        return str(Path.home())

    def reset_to_defaults(self):
        """Resets all configuration values to defaults."""
        self._data = dict(DEFAULT_CONFIG)
        self._data["custom_theme"] = dict(DEFAULT_CONFIG["custom_theme"])
        self.save()
        for k, v in self._data.items():
            self._notify(k, v)


# Global Shared Storage Instance
terminal_storage = TerminalStorage()

__all__ = ["TerminalStorage", "terminal_storage"]
