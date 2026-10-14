"""
Vitre Terminal - Configuration Management
Handles persistent user preferences and terminal styling settings.
"""

import os
import json
import shutil
from pathlib import Path
from typing import Dict, Any, List


DEFAULT_CONFIG: Dict[str, Any] = {
    # Typography
    "font_family": "JetBrains Mono, Fira Code, DejaVu Sans Mono, Cascadia Code, Consolas, monospace",
    "font_size": 13,
    "line_height": 1.2,
    
    # Theme & Visuals
    "theme": "vitre-dark",
    "opacity": 0.63,
    "blur_enabled": True,
    "cursor_shape": "beam",  # "block", "beam", "underline" — thin beam default
    "cursor_blink": True,
    
    # Shell & Environment
    "shell": "",  # Empty means auto-detect
    "working_dir_mode": "home",  # "home", "last", "custom"
    "custom_working_dir": "",
    "scrollback_lines": 10000,
    
    # Interaction & Audio
    "bell_mode": "visual",  # "none", "visual", "sound"
    "copy_on_select": False,
    "paste_on_right_click": False,
    "close_tab_on_exit": True,
    "confirm_close_multiple_tabs": True,
    
    # Custom Theme Overrides (if theme == "custom")
    "custom_theme": {
        "name": "Custom",
        "background": "#0f172a",
        "foreground": "#e2e8f0",
        "cursor": "#38bdf8",
        "selection": "#1e3a8a",
        "black": "#0f172a",
        "red": "#f87171",
        "green": "#4ade80",
        "yellow": "#facc15",
        "blue": "#38bdf8",
        "magenta": "#c084fc",
        "cyan": "#2dd4bf",
        "white": "#f8fafc",
        "bright_black": "#475569",
        "bright_red": "#ef4444",
        "bright_green": "#22c55e",
        "bright_yellow": "#eab308",
        "bright_blue": "#0ea5e9",
        "bright_magenta": "#a855f7",
        "bright_cyan": "#14b8a6",
        "bright_white": "#ffffff"
    }
}


class TerminalConfig:
    """Manages terminal preferences with auto-save and subscriber notification."""
    
    def __init__(self):
        self._config_dir = Path.home() / ".config" / "vitre"
        self._config_file = self._config_dir / "terminal.json"
        self._data: Dict[str, Any] = dict(DEFAULT_CONFIG)
        self._subscribers: List[callable] = []
        self.load()

    def load(self):
        """Loads configuration from JSON file or initializes defaults."""
        try:
            if self._config_file.exists():
                with open(self._config_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        # Merge recursively with defaults
                        for k, v in loaded.items():
                            if k == "custom_theme" and isinstance(v, dict):
                                self._data["custom_theme"].update(v)
                            else:
                                self._data[k] = v
                # Migrate legacy thick block cursor to thin beam per new spec
                if self._data.get("cursor_shape") == "block":
                    self._data["cursor_shape"] = "beam"
                    self.save()
            else:
                self.save()
        except Exception as err:
            print(f"[Vitre Terminal Config] Warning: Failed to load config: {err}")

    def save(self):
        """Saves current configuration to JSON file."""
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            with open(self._config_file, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as err:
            print(f"[Vitre Terminal Config] Warning: Failed to save config: {err}")

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieves a configuration value."""
        return self._data.get(key, default if default is not None else DEFAULT_CONFIG.get(key))

    def set(self, key: str, value: Any, auto_save: bool = True):
        """Sets a configuration value and notifies subscribers."""
        self._data[key] = value
        if auto_save:
            self.save()
        self._notify(key, value)

    def update(self, new_data: Dict[str, Any], auto_save: bool = True):
        """Updates multiple configuration keys at once."""
        for k, v in new_data.items():
            self._data[k] = v
        if auto_save:
            self.save()
        for k, v in new_data.items():
            self._notify(k, v)

    def reset_to_defaults(self):
        """Resets all configuration values to defaults."""
        self._data = dict(DEFAULT_CONFIG)
        self._data["custom_theme"] = dict(DEFAULT_CONFIG["custom_theme"])
        self.save()
        for k, v in self._data.items():
            self._notify(k, v)

    def subscribe(self, callback: callable):
        """Subscribes to configuration change events."""
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: callable):
        """Unsubscribes from configuration change events."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def _notify(self, key: str, value: Any):
        """Dispatches change notifications to all subscribers."""
        for sub in list(self._subscribers):
            try:
                sub(key, value)
            except Exception as err:
                print(f"[Vitre Terminal Config] Error in subscriber callback: {err}")

    @property
    def font_family(self) -> str:
        return self.get("font_family")

    @property
    def font_size(self) -> int:
        return int(self.get("font_size", 13))

    @property
    def line_height(self) -> float:
        return float(self.get("line_height", 1.2))

    @property
    def theme_name(self) -> str:
        return str(self.get("theme", "vitre-dark"))

    @property
    def opacity(self) -> float:
        # 0.63 matches the embedded QVitre window tint (alpha 160/255). The
        # old 0.92 default was ~92% opaque, which completely hid the blurred
        # wallpaper and made the terminal look like a flat black rectangle.
        return float(self.get("opacity", 0.63))

    @property
    def blur_enabled(self) -> bool:
        return bool(self.get("blur_enabled", True))

    @property
    def cursor_shape(self) -> str:
        return str(self.get("cursor_shape", "beam"))

    @property
    def cursor_blink(self) -> bool:
        return bool(self.get("cursor_blink", True))

    @property
    def bell_mode(self) -> str:
        return str(self.get("bell_mode", "visual"))

    @property
    def scrollback_lines(self) -> int:
        return int(self.get("scrollback_lines", 10000))

    @property
    def copy_on_select(self) -> bool:
        return bool(self.get("copy_on_select", False))

    @property
    def paste_on_right_click(self) -> bool:
        return bool(self.get("paste_on_right_click", False))

    @property
    def close_tab_on_exit(self) -> bool:
        return bool(self.get("close_tab_on_exit", True))

    def get_resolved_shell(self) -> str:
        """Determines the shell binary path to execute."""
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


# Global singleton configuration instance
terminal_config = TerminalConfig()
