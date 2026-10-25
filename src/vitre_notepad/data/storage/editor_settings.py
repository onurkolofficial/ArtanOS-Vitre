# -*- coding: utf-8 -*-
"""
Vitre Notepad - Editor Settings Persistence
Tracks user preferences for typography, wrapping, previewing, and tab size.
"""

import json
from pathlib import Path
from typing import Optional, Any
from src.vitre_notepad.core.constants import DEFAULT_FONT_FAMILY, DEFAULT_FONT_SIZE, DEFAULT_TAB_WIDTH


class EditorSettings:
    """Manages notepad editor configuration persistence."""

    def __init__(self, config_dir: Optional[Path] = None):
        self._config_dir = config_dir or (Path.home() / ".config" / "artan")
        self._settings_file = self._config_dir / "notepad_settings.json"

        self.word_wrap: bool = True
        self.markdown_preview: bool = False
        self.font_family: str = DEFAULT_FONT_FAMILY
        self.font_size: int = DEFAULT_FONT_SIZE
        self.tab_size: int = DEFAULT_TAB_WIDTH
        self.show_line_numbers: bool = False

        self.load()

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieves a configuration value by key."""
        return getattr(self, key, default)

    def set(self, key: str, value: Any, auto_save: bool = True):
        """Sets a configuration value and optionally auto-saves."""
        setattr(self, key, value)
        if auto_save:
            self.save()

    def load(self):
        """Loads settings from JSON disk storage."""
        if not self._settings_file.exists():
            return
        try:
            with open(self._settings_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    self.word_wrap = bool(data.get("word_wrap", True))
                    self.markdown_preview = bool(data.get("markdown_preview", False))
                    self.font_family = str(data.get("font_family", DEFAULT_FONT_FAMILY))
                    self.font_size = int(data.get("font_size", DEFAULT_FONT_SIZE))
                    self.tab_size = int(data.get("tab_size", DEFAULT_TAB_WIDTH))
                    self.show_line_numbers = bool(data.get("show_line_numbers", False))
        except Exception:
            pass

    def save(self):
        """Persists settings to JSON disk storage."""
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            with open(self._settings_file, "w", encoding="utf-8") as f:
                json.dump({
                    "word_wrap": self.word_wrap,
                    "markdown_preview": self.markdown_preview,
                    "font_family": self.font_family,
                    "font_size": self.font_size,
                    "tab_size": self.tab_size,
                    "show_line_numbers": self.show_line_numbers,
                }, f, indent=2)
        except Exception:
            pass


__all__ = ["EditorSettings"]
